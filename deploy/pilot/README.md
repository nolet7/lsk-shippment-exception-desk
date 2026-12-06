# LSK Shipment Exception Desk pilot

Run a supervised, synthetic-data pilot on a dedicated Google Compute Engine VM. The five Operations apps own orders, dispatch, scale records, carrier invoices and Finance decisions. The FDE desk reads the same versioned ledger and provides an exception queue, specialist agents, grounded chat and observability. This release is a single-VM pilot with shared training credentials.

## Release stages

| Stage | Operator action | Acceptance evidence |
|---|---|---|
| Baseline | Open one shipment in all five Operations apps. | Record what each team captures and how long manual reconciliation takes. |
| Assisted review | Compare that shipment in the FDE desk and run the relevant agent. | Show both financial proposals, supporting IDs and procedure, and the tool receipt when OpenRouter succeeds. |
| Business handoff | Record a decision in Financial Operations and verify it in the viewer. | Confirm only the operator journal changed and a source correction produces a new revision. |
| Pilot decision | Review chat fallbacks, latency, citation coverage, and measured manual versus assisted review time. | Record a go, hold, or stop decision with evidence. The pilot does not change payment or billing workflows. |

## Deploy

From the pilot repository or branch root, use Bash with Git and an authenticated Google Cloud CLI. Use an account with the required Compute Engine, network, service enablement and IAP SSH permissions on a billing-enabled sandbox project.

```bash
export PROJECT_ID=ai-platform-lab-509800 ZONE=us-central1-a
bash deploy/pilot/deploy.sh
```

The wrapper targets `lsk-pilot` only. It provisions its own VPC, IAP SSH firewall rule and Debian e2-small VM, then installs and checks Operations and the read-only viewer. The existing PoC VM can run alongside it. The pilot has its own persistent SQLite ledger and telemetry store. Reruns reuse the labeled VM and its disk. Operations source data stays on the pilot disk.

In a separate terminal, open both tunnels. Local ports 8200 and 8210 allow the pilot to run alongside local PoC tunnels.

```bash
gcloud compute ssh lsk-pilot --project="$PROJECT_ID" --zone="$ZONE" --tunnel-through-iap -- \
  -N -L 127.0.0.1:8200:127.0.0.1:8100 -L 127.0.0.1:8210:127.0.0.1:8110
```

Use **operator** on [Operations](http://127.0.0.1:8200/) and **viewer** on the [FDE desk](http://127.0.0.1:8210/). Retrieve the generated passwords privately via owner SSH from `/etc/lsk-legacy.env` and `/etc/lsk-poc.env` respectively. For reviewed demo data only, optionally use `sudo bash /opt/lsk-poc/current/deploy/poc/configure-ai.sh openrouter` inside the VM to enable model tool calling. The workflow also works with local evidence lookup.

Load and verify demo cohort A through the Operations API over the tunnel:

```bash
python -m demos.load_shipments load --port 8200
python -m demos.load_shipments verify --port 8200
```

Open [DEMO-A-2002](http://127.0.0.1:8210/case/DEMO-A-2002). Ask why the payable is held. Expect a $75 variance and a freight policy citation. Check [agent observability](http://127.0.0.1:8210/observability) for the executed tool, provider receipt or fallback. Open [Financial Operations](http://127.0.0.1:8200/apps/accounting?case=DEMO-A-2002) to practice the human handoff.

## Operations

Record the VM name, zone, release commit, fixture batch and runtime evidence. Use `systemctl status lsk-legacy lsk-poc` and `journalctl -u lsk-poc` on the VM to diagnose a failed service. The existing installers run smoke checks and attempt rollback on failed readiness. Keep the separate pilot VM stopped between sessions if it is idle. Its disk persists and may incur storage charges. See the [architecture](../../docs/architecture/workflows.md) and [delivery gates](../../docs/capstone/coverage.md) for the limits of a single-VM pilot.
