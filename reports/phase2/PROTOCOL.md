# Phase 2 development protocol

Use the checksum-verified Amazon campaign archive. Reuse Phase 1's March 16-April 17 forecast dates, four expanding training folds, 28-day active catalog, five daily alerts, seven-day cooldown, deterministic tie ordering and seven-day recruitment outcome. Fit scalers on training decisions only. The latest training decision is eight days before a fold starts. Never input recruitment dates, IDs or future activity to the network.

Train a small additive two-branch neural ranker. One branch encodes recent activity and rating history. The other encodes a product's two-hop reviewer neighborhood, including overlap, reviewer breadth and timing of linked reviews. Each branch outputs a signed scalar. Fit the full network jointly using class-balanced binary cross-entropy on product-days. Train separate activity-only and graph-only networks on the same folds. Fix seed 13, hidden width 12, six epochs, Adam at 0.003 and batch size 1024 before inspecting results. No outcome-driven model selection.

Use unique campaigns warned about one to seven days in advance as the primary outcome. Compare all seven archived queues and the two ablations, holding workload fixed. Report misses, conditional median lead and paired calendar-block uncertainty against volume. April has been explored. Leave May sealed for a separately approved validation protocol.
