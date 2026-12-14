// One outbound FIFO per connection, drained by a single writer task (realtime_protocol.md §C): fill, pnl, reply and
// pong frames leave in the order they were produced. P&L is coalesced (only the latest per account waits in the queue).
// Bounded: on overflow a P&L frame is dropped (the next one replaces it); a fill / reply / history frame is NEVER
// dropped: Enqueue returns false and the caller aborts the socket, so the reconnect + history replay recovers it.
using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace AnkhReflect.Core
{
    public sealed class OutQueue
    {
        readonly object _gate = new object();
        readonly LinkedList<string> _items = new LinkedList<string>();
        readonly Dictionary<string, LinkedListNode<string>> _pnl = new Dictionary<string, LinkedListNode<string>>();
        readonly Dictionary<LinkedListNode<string>, string> _pnlKey = new Dictionary<LinkedListNode<string>, string>();
        readonly SemaphoreSlim _signal = new SemaphoreSlim(0, int.MaxValue);
        readonly int _capacity;

        public int DroppedPnl { get; private set; }

        public OutQueue(int capacity) { _capacity = Math.Max(2, capacity); }

        public int Count { get { lock (_gate) return _items.Count; } }

        /// <summary>A fill, reply, pong or history frame. False = queue full: the caller must abort the socket.</summary>
        public bool Enqueue(string frame)
        {
            lock (_gate)
            {
                if (_items.Count >= _capacity && !DropOnePnlLocked()) return false;
                _items.AddLast(frame);
            }
            _signal.Release();
            return true;
        }

        /// <summary>A P&amp;L frame: replaces a queued P&amp;L of the same account, else joins the tail. Dropped when full.</summary>
        public void EnqueuePnl(string account, string frame)
        {
            string key = account ?? "";
            lock (_gate)
            {
                LinkedListNode<string> node;
                if (_pnl.TryGetValue(key, out node)) { node.Value = frame; return; }
                if (_items.Count >= _capacity) { DroppedPnl++; return; }
                node = _items.AddLast(frame);
                _pnl[key] = node; _pnlKey[node] = key;
            }
            _signal.Release();
        }

        bool DropOnePnlLocked()
        {
            for (LinkedListNode<string> n = _items.First; n != null; n = n.Next)
            {
                string key;
                if (!_pnlKey.TryGetValue(n, out key)) continue;
                _items.Remove(n); _pnlKey.Remove(n); _pnl.Remove(key);
                DroppedPnl++;
                _signal.Wait(0); // one fewer item to signal for
                return true;
            }
            return false;
        }

        /// <summary>Waits for the next frame (FIFO). Throws OperationCanceledException when ct is cancelled.</summary>
        public async Task<string> DequeueAsync(CancellationToken ct)
        {
            while (true)
            {
                await _signal.WaitAsync(ct).ConfigureAwait(false);
                lock (_gate)
                {
                    LinkedListNode<string> n = _items.First;
                    if (n == null) continue;
                    _items.RemoveFirst();
                    string key;
                    if (_pnlKey.TryGetValue(n, out key)) { _pnlKey.Remove(n); _pnl.Remove(key); }
                    return n.Value;
                }
            }
        }
    }
}
