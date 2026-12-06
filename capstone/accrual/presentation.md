# Month-end freight accrual · FDE demo

## 1. The close decision
**Slide:** Delivered freight can be payable before its invoice arrives.

**Talk track:** Finance needs a defensible estimate at November close. A current-state query can accidentally include invoices received in December and understate November exposure.

## 2. The source contract
**Slide:** Shipment → observed revision → delivery, rate card and invoice → close cutoff.

**Talk track:** Replay only revisions observed by close. Use the latest eligible shipment revision, reconcile delivery and invoicing, and flag missing rate evidence. A conflicting source revision stops the calculation.

## 3. Live walkthrough
**Slide:** November preview · USD 1,050.05 across two shipments.

**Talk track:** Run the CLI, show A-1001 accrued using revision 1, and point out that its December invoice cannot change November's historical answer. Show A-1003 withheld for manual review and the BOL and rate-card evidence for accrued rows.

## 4. Decision and handoff
**Slide:** Finance signs off; Operations owns source corrections.

**Talk track:** Ask the sponsor to compare manual and assisted review on matched cases. Track time, false clearances and review cost. Present a staged go, hold or stop decision after the readout.
