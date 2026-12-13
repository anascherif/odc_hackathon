# Headline numbers

Computed by `scripts/headline_numbers.py` through the app's services on the real tables (SmartCare window 22 Nov to 10 Dec 2026). Re-run it after every rebuild.

## The country

- **229,593 customers**, of whom **65,235 have a measured experience** (28.4 %). The others are never averaged.
- **2,718 measured customers are below 65** (4.2 %); national mean score **83.2/100**.
- Why they are below 65: **2,104 have a good experience but a little-used line** (a usage and offer matter); network 148, device 9, customer side 281, undetermined 176.
- Value at risk (value × churn × (1 + gravity)): **1,025,528 TND**; expected churners **2,223**.

## Where it hurts

- **Sidi Bou Zid**: 14.2 % of measured customers below 65 (95 of 670).
- **Kassérine**: 12.0 % of measured customers below 65 (64 of 532).
- **Kairouan**: 12.0 % of measured customers below 65 (128 of 1063).
- Sites where the network looks fine but customers are unhappy: **136** (look at devices and offers there, not the radio).

## The hero site

- **Z98_0040**, Béja Nord (Béja): first by the site rule P = N × G × (1 + Rec), P = 22.0, 21 customers below 65, recurrence 0.0.
- Digital twin, recommended fix **Load rebalancing**: network score 71.6 → 79.7–87.7; QoE improved for 1–2 customers; brought above 65: 0–0.
- Why so modest: 87 % of this site's sessions are on 5G: no gain is counted for them (no measurable link between KPIs and 5G session quality).

## Silent pain and complaints

- **1,864 silent sufferers** (bad QoE, no contact in 3 months, churn risk in the top third), worth **77,661 TND** by the priority rule. They will not call; we call them.
- Technical complaints confirmed by the customer's own measurements: **20 %** of the measurable ones (2,475 of 12,414).
- Repeat callers: **1,572**; unresolved (same family the next month): **908**.
- Bad starts: **2,474** of 32,344 new customers; first reason: repeated contacts with customer care.
