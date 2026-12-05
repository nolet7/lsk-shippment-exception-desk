# LSK FDE proof of concept

**CTO mandate:** show, for one flat-rate lane, which financial decision is waiting, which role owns the discrepancy, and which records justify the recommendation. Use a shadow pilot to decide whether to expand. The deployed legacy portal remains the system of record.

## Run on the existing Google Cloud VM

From the existing repository in Git Bash:

    git fetch origin refs/heads/poc:refs/remotes/origin/poc
    git switch poc
    git pull --ff-only origin poc
    export PROJECT_ID=ai-platform-lab-509800
    export ZONE=us-central1-a
    bash deploy/poc/deploy.sh

On first checkout from the earlier single-branch clone, use **git switch -c poc origin/poc** if Git does not automatically resolve the local branch. The PoC installs its own systemd service and virtual environment alongside the existing application. It reads /var/lib/lsk-legacy/registers.db in SQLite read-only mode. The VM needs package-download egress and enough disk for Python, NumPy and scikit-learn. The installer reuses the existing ledger and keeps previous releases.

To inspect it privately as the owner, retrieve the viewer password, then open a second tunnel:

    gcloud compute ssh lsk-legacy --project="$PROJECT_ID" --zone="$ZONE" --tunnel-through-iap --command="sudo cut -d= -f2 /etc/lsk-poc.env"
    gcloud compute ssh lsk-legacy --project="$PROJECT_ID" --zone="$ZONE" --tunnel-through-iap -- -N -L 127.0.0.1:8110:127.0.0.1:8110

Open http://127.0.0.1:8110/ as **viewer**. Keep the original operator tunnel on 8100 if you want to demonstrate correcting a ticket.

## Six-minute CTO demonstration

1. Select S-1042. Use “Open legacy order” and the five departmental tabs to inspect individual source records. Record active time to write down the two decisions and evidence IDs. These are view-only presentations of the current legacy records.
2. Click “Compare with the FDE recommendation.” The combined view shows a 240 kg discrepancy and an $80 carrier overage in the original seed. Scales owns the ticket review; Freight Sourcing owns the rate review. If operators already corrected S-1042, use DEMO-A-2001 with its original 250 kg/$75 discrepancy or show the current decision instead.
3. Compare Finance's recorded status with the proposed billing and payable dispositions. Ask “Which carrier invoice and lane rate should I check?” Show the procedure revision and transaction IDs. Ask a question outside the open exceptions and demonstrate escalation.
4. In the operator portal correct a verified training ticket; refresh the PoC. Only the affected recommendation changes. The source revision changes; the Finance journal retains the operator's recorded decision.
5. Return to the risk-ranked queue. The risk score orders human review. The rules determine holds. Missing source registers produce an evidence request.
6. Record participant, shipment, cohort, workflow, active seconds, correct billing, correct payable, cited records and overrides. Counterbalance order across reviewers or use matched unseen cases to reduce learning bias. Compare median minutes, erroneous clearances, citation support, adoption and cost per reviewed case. The existing 400 cases/month, 75% adoption and eight minutes saved are planning assumptions. Actual business impact requires pilot observations.

## External reviewer: private access to the live legacy records and PoC

For a one-off presentation, share your browser window during a call. For independent browsing, use an invited Google identity and an IAP tunnel to **8110**. The external reviewer can navigate all five legacy modules and the FDE comparison for allowlisted training shipments. They cannot use this service to edit records, post invoices or approve payments. No customer writes, SSH role or operator credential is needed.

**Owner setup after the service is working locally:**

1. Review the training records and notes you intend to share. By default only S-1042 through S-1044 and DEMO-A-2001 through DEMO-A-2007 are eligible. For a narrower demo, set SHOWCASE_CASES in a systemd override (Service / Environment) and restart lsk-poc. Reviewers see current fields, notes and commercial rates on those cases. Keep port 8100 on loopback.
2. On the dedicated LSK VPC only, permit IAP TCP forwarding to the viewer service:

       gcloud compute firewall-rules create lsk-poc-iap-view --project="$PROJECT_ID" --network=lsk-legacy-net --direction=INGRESS --allow=tcp:8110 --source-ranges=35.235.240.0/20 --target-tags=lsk-legacy-iap

   Inspect existing firewall policies for broader ingress before installing this listener. Reuse the rule on subsequent runs.
3. In Google Cloud Console → Security → Identity-Aware Proxy → SSH and TCP resources, select just the **lsk-legacy** VM. Add the reviewer's Google email as **IAP-secured Tunnel User** with IAM condition **destination.port == 8110**. Ensure your organization permits that external principal. For gcloud instance discovery, grant a project custom role limited to **compute.instances.get** and **compute.instances.list**. An IAM administrator may need to create and assign it. Do not grant SSH, Editor or Owner.
4. Give the viewer the viewer password through a private channel and the command below. The supervisor retains the separate operator password.

**Reviewer runs on their computer:**

    gcloud auth login
    gcloud compute start-iap-tunnel lsk-legacy 8110 --project=ai-platform-lab-509800 --zone=us-central1-a --local-host-port=127.0.0.1:8110

Keep that terminal open. Visit http://127.0.0.1:8110/ and sign in as **viewer**. Open “Open legacy order” on the desired shipment. A localhost link alone only works on a computer with an active tunnel. If IAP denies access, verify account, instance binding, port condition and Compute discovery permissions. If connection is refused, check service status and the firewall rule.

**Revoke:** remove the reviewer's IAP binding and project discovery grant. For an immediate full shutdown of the showcase stop lsk-poc on the VM, remove the viewer firewall rule when unused, and rotate the viewer password before restarting for another cohort. The legacy service runs independently. Google references: [IAP TCP access and permissions](https://docs.cloud.google.com/iap/docs/using-tcp-forwarding) and [start-iap-tunnel](https://docs.cloud.google.com/sdk/gcloud/reference/compute/start-iap-tunnel).

## Run the AI investigation

Open an allowlisted shipment in the viewer on port 8110. Under **AI investigation**, choose **Carrier payable first**, **Customer billing first**, or **Finance handoff**. Each run reads the current order, dispatch, scale ticket, freight invoice and available Finance journal. Rules compute discrepancies, a locally trained synthetic ML model scores cutoff risk, and each open exception selects its versioned procedure and owner. The reviewer sees the proposed decisions beside the recorded Finance decisions. Use the operator portal on port 8100 for human review and sign-off.

For the original DEMO-A-2001, show the 250 kg shortfall and the $75 freight overage. In this training scenario, after simulating independent confirmation of the scale correction, change gross weight to 40,000 kg with tare 16,000 kg in Weighbridge. Reload the case and run the investigation again. Billing becomes ready for review while the disputed carrier charge still needs Freight Sourcing. This exercise adds a scale revision. Record the Finance decision separately.

**Optional Gemini planning.** The default workflow runs locally. To enable the model, use a supported Vertex AI express mode model and key. The planner receives the selected focus, shipment revision, open findings, transaction references, procedures and cutoff hours. It orders the handoff. The application checks every returned procedure and record reference before display and uses local findings when the model is unavailable. Only enable this for approved demo data. Provider calls may incur charges.

After deploying, connect to the VM through the owner SSH tunnel and run this inside its shell:

    sudo bash /opt/lsk-poc/current/deploy/poc/configure-ai.sh

Enter the model ID and key at the prompts. Open a shipment with an exception and run the investigation. A successful provider response displays **Gemini investigation planner** with the model ID. To switch back to local mode, remove /etc/lsk-poc-ai.env on the VM and restart lsk-poc.

### Use OpenRouter for the investigation

After deploying this branch, SSH into the training VM. Run:

    sudo bash /opt/lsk-poc/current/deploy/poc/configure-ai.sh openrouter

Press Enter to select **openai/gpt-4o-mini**, or type a compatible OpenRouter provider/model ID that supports JSON output. Paste an OpenRouter API key at the hidden prompt. The script stores LSK_AI_PROVIDER, OPENROUTER_MODEL and OPENROUTER_API_KEY in the root-only /etc/lsk-poc-ai.env file and restarts the viewer. Run it again to rotate the key or change the model. Create a key at https://openrouter.ai/settings/keys. The selected provider receives the investigation packet described above and charges apply to the OpenRouter account.

Open a case with an open exception and choose a review focus. A validated answer shows **OpenRouter investigation planner** and your model ID. A provider or validation failure displays a warning and the local handoff.
