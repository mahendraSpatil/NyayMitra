# Deploying NyayMitra (Oracle Cloud Always Free)

One Ubuntu VM runs everything: Postgres, the backend (with OCR), the AI
model (llama.cpp) and Caddy (automatic HTTPS). Cloudinary stays as it is.
Phones find the server by themselves once it is published (step 6).

**Cost: free.** Oracle's Always Free tier includes an Arm VM with 2 cores
and 12 GB RAM, with no time limit. Sign-up needs a credit card, or a debit
card that works like one, for identity checks only: Oracle may place a
temporary hold that the bank releases, not a charge. Stay inside the
Always Free shapes below and nothing is ever billed.

**Speed.** 2 cloud cores are slower than the laptop: a chat answer takes
about 1–3 minutes. Everything else (login, cases, uploads, OCR) is quick.

Any other Ubuntu VM with at least 8 GB RAM works too (Azure, Google
Cloud): create it, open ports 22/80/443, and follow steps 4–6.

Checked on 8 and 10 Dec 2026, in Docker: backend image build, migrations,
demo accounts, health check, chat through the llama.cpp container (which
also ships for Arm), and the firewall step. The HTTPS certificate needs
the real VM.

## 1. Sign up (about 10 minutes)

<https://www.oracle.com/cloud/free/> → **Start for free**. Choose home
region **India West (Mumbai)** or **India South (Hyderabad)**. It can't be
changed later, and Always Free VMs only run in the home region.

## 2. Create the VM (Oracle console)

Menu → **Compute → Instances → Create instance**:

- Name: `nyaymitra`
- Image and shape → **Change shape** → **Ampere** → `VM.Standard.A1.Flex`,
  **2 OCPUs, 12 GB memory** (the Always Free maximum). Image: **Canonical
  Ubuntu 24.04** (the Arm/aarch64 build is picked automatically).
- Networking: **Create new virtual cloud network**, public subnet,
  **Assign a public IPv4 address**: yes.
- SSH keys: **Generate a key pair for me** → **Save private key**
  (`ssh-key-….key`). Keep that file safe.
- Boot volume: the default (about 47 GB) is enough.
- **Create**. "Out of capacity" means that data centre has no free Arm VMs
  right now: pick another availability domain, or retry later.

Then open the web ports. Instance → **Subnet** link → **Security** (or
Security Lists) → Default Security List → **Add Ingress Rules**:

| Source CIDR | Protocol | Destination port |
|---|---|---|
| 0.0.0.0/0 | TCP | 80 |
| 0.0.0.0/0 | TCP | 443 |

(Port 22 is already open. `setup.sh` opens 80/443 in the VM's own firewall too.)

## 3. Log in to the VM (PowerShell on the laptop)

```powershell
cd $HOME\Downloads
icacls .\ssh-key-*.key /inheritance:r /grant:r "$($env:USERNAME):R"
ssh -i (Get-Item .\ssh-key-*.key).Name ubuntu@<public IP from the instance page>
```

Type `yes` the first time. Everything below runs on the VM.

## 4. Get the code and the model

```bash
git clone https://github.com/mahendraSpatil/NyayMitra.git
cd NyayMitra/deploy
```

The model (4.4 GB), pick one:

- **Faster: straight from Google Drive.** Ask Vedant to set
  `nyaymitra-v2.gguf` in his Drive to "Anyone with the link". `setup.sh`
  asks for the link and downloads it at datacenter speed. He can turn
  sharing off again afterwards.
- **From the laptop** (a second PowerShell window; slow on home upload):
  ```powershell
  scp -i $HOME\Downloads\ssh-key-....key D:\models\nyaymitra-v2.gguf ubuntu@<IP>:~/NyayMitra/deploy/models/
  ```
  Run `mkdir -p ~/NyayMitra/deploy/models` on the VM first.

Either way, `setup.sh` checks the file's SHA-256 against Vedant's manifest.

## 5. Run the setup

```bash
bash setup.sh
```

- **Domain:** press Enter to use the free `<ip>.sslip.io` address.
- **Cloudinary:** paste the three values from `D:\EDI_5\backend\.env`.

It generates the other secrets, installs Docker, opens the firewall,
starts everything, and creates the three demo accounts with a new random
password. The first run takes about 15 minutes. Then:

```bash
curl https://<domain>/health    # "llm":true once the model has loaded (~2 min)
cat demo-accounts.txt           # the demo logins
```

## 6. Point the phones at it (laptop)

```powershell
powershell -ExecutionPolicy Bypass -File D:\EDI_5\demo\use_cloud_server.ps1 -Url https://<domain>
```

Installed apps pick the new address up by themselves within a minute.
From then on `start_demo.ps1` leaves phones on the cloud server while it
is up (add `-Publish` to move them back to the laptop).

For a fresh APK with the address built in: GitHub → Settings → Secrets
and variables → Actions → **Variables** → `API_BASE_URL` =
`https://<domain>`, then Actions → Android APK → Run workflow.

## Day to day

| Task | How (in `~/NyayMitra/deploy`) |
|---|---|
| Update after a push | `cd ~/NyayMitra && git pull && cd deploy && docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build` |
| Backend logs | `docker compose -f docker-compose.prod.yml logs -f backend` |
| Model logs | `docker compose -f docker-compose.prod.yml logs -f llama` |
| Restart everything | `docker compose -f docker-compose.prod.yml --env-file .env.prod restart` |

It can stay on all the time: Always Free doesn't run out.

## Notes

- **Idle VMs.** Oracle may reclaim Always Free VMs that stay almost
  unused (CPU, network and memory all low) for a week. The loaded model
  keeps memory use high, and a demo now and then keeps it active.
- **Demo accounts.** `setup.sh` gives them a random password: the repo is
  public, so the laptop's `NyayMitra@Dev1` would let anyone in.
- **Open findings.** The study guide's findings (IDOR in confirm-upload, no
  login rate limit, NUL crash) apply here too. Fine for a demo with test
  data; fix them before real families use it.
- **Data location.** A Mumbai or Hyderabad home region keeps the database
  and the model in India. Uploaded files stay wherever your Cloudinary
  account stores them.
