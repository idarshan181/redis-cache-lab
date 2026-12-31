# Walkthrough: check I understand it

Answer these without looking at the code. Then check against the code and the running demo.

1. Click "Cache-aside", "RESET REDIS CACHE", "60 s", then "GET DATA". About 20 s later click "10 s", then click "GET DATA" every 5 s. When do you get the first MISS after the opening one, and what do the `products:all` card's "TTL" and "Last access" lines do until then? What TTL does the key have after that MISS?
2. With product 1 not already priced 9999, open "Stale cache" and click "Simulate stale cache". Do not click "FIX". Instead, use "UPDATE RECORD" to change only the price of product 2 (Skillet), then click "GET DATA". What price does the `products:all` card show for product 1, does the "STALE CACHE DETECTED" banner remain, and why? Would your answer change in "Write-through" mode?
3. Click "Write-through", then "RESET REDIS CACHE". Note "Reads", "Writes", "Cache hits" and "Cache misses". Change the price of product 2 with "UPDATE RECORD", then click "GET DATA". After each of those two clicks, say which of the four numbers moved and what statement "Query log" shows. Repeat the whole run in "Cache-aside" and explain every difference.
