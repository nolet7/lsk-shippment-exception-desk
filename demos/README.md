# Load a training cohort into LSK Operations Suite

From Git Bash, in the repository folder on deploy/gcloud-legacy, run **git pull --ff-only origin deploy/gcloud-legacy**. No server redeploy is needed for this client. Use Python 3; on Windows use the py launcher as below (or replace py -3 with python).

1. Keep the existing tunnel open. To start one in a separate terminal:

       gcloud compute ssh lsk-legacy --project=ai-platform-lab-509800 --zone=us-central1-a --tunnel-through-iap -- -N -L 127.0.0.1:8100:127.0.0.1:8100

2. In another terminal in the repository:

       py -3 -m demos.load_shipments list
       py -3 -m demos.load_shipments load
       py -3 -m demos.load_shipments verify

   Enter the portal's operator password when prompted. The standard-library client uses the tunnel, authenticates as operator, creates missing register entries, and reads them back. A 401 means the operator password was rejected. If OPERATIONS_PASSWORD contains an old local password, unset it to use the interactive prompt. A connection failure means the local port or tunnel needs attention. For a non-default local port, pass --port.

3. Refresh http://127.0.0.1:8100/ and choose DEMO-A-2001. Navigate between departmental modules with that shipment selected. All Accounting records start unreviewed. The table is the answer key for the manual exercise; entries refer to a single-line, flat-rate load with a 100 kg tolerance.

| Suffix | What to look for | Customer billing | Carrier payable |
|---|---|---|---|
| 2001 | Ticket net 23,750 kg vs BOL 24,000 kg; freight $1,025 vs $950 | Hold | Hold |
| 2002 | Weight matches, freight $75 over | Ready for review | Hold |
| 2003 | All records match | Ready for review | Ready for review |
| 2004 | PO $725 vs contract $700 per metric tonne | Hold | Ready for review |
| 2005 | BOL present, scale ticket and weights missing | Hold | Ready for review |
| 2006 | Net 23,900 kg, exactly 100 kg short | Ready for review | Ready for review |
| 2007 | Net 23,899 kg, 101 kg short | Hold | Ready for review |

**Walkthrough.** In Order Management verify quantity and contract price. In Dispatch read the BOL. In Weighbridge subtract tare from gross. In Freight Audit compare carrier invoice and agreed rate. In Financial Operations enter the two dispositions and a note naming the supporting records. For 2001, record both holds, correct gross weight to 40,000 kg in Weighbridge, then revisit Finance. The operator can now clear the billing hold while retaining the freight hold. Inspect revision history to explain who must revisit a decision after source data changes.

**Reruns.** Load resumes missing records and compares the original revision. Later edits remain intact. Verify performs only reads. To start another exercise from scratch use **py -3 -m demos.load_shipments load --batch B**; each shipment gets its own DEMO-B ID. IDs are separate from the original S-1042 fixtures and automated GCLOUD-TEST shipments.

## Generate ongoing operations traffic

Keep the SSH tunnel to the VM open. From a second Git Bash window in the repository run:

    py -3 -m demos.traffic --batch SHIFT01 --count 30 --interval 2
    py -3 -m demos.traffic --batch SHIFT01 --count 30 --verify

The script uses only Python's standard library and prompts for the operator password. Each shipment generates five departmental records, a simulated Finance review, and, on selected shipments, a corrected ticket and a second Finance review. The six scenarios rotate in order: clean, freight dispute, weight correction, commercial mismatch, missing scale ticket, and combined weight/freight discrepancy. Every six shipments create 40 revision rows when the batch is new. This simulates operator activity; the generated reviews carry a synthetic note.

Refresh the shipment directory and open TRAFFIC-SHIFT01-0006. The weight correction clears customer billing for review while the freight hold stays open. Expand the Accounting and Weighbridge histories to see why. Ctrl+C stops new activity; repeat the same command to resume. A fresh batch name creates fresh IDs. A conflicting manual edit stops the run and preserves the existing records. Use --interval 10 --count 360 for roughly an hour at one new shipment per ten seconds plus request time. This is functional traffic, not a throughput benchmark.

The VM service sets DB_PATH=/var/lib/lsk-legacy/registers.db. All five registers share the SQLite entries table; its primary key is (register, shipment, revision). The body column holds the validated JSON record, and recorded_at is the revision timestamp. Page views and GET requests do not append business revisions. Verification reads the records back from the API. For a disk-level check, SSH to the VM and run:

    sudo python3 - <<'PY'
    import sqlite3
    db = sqlite3.connect("file:/var/lib/lsk-legacy/registers.db?mode=ro", uri=True)
    for row in db.execute("SELECT register, COUNT(DISTINCT shipment), COUNT(*) FROM entries WHERE shipment GLOB ? GROUP BY register ORDER BY register", ("TRAFFIC-SHIFT01-*",)):
        print(*row)
    PY

The three columns are department, distinct shipments and saved revisions. Application restarts and redeployments reuse the same database. Retain or back up the persistent disk when replacing the VM.
