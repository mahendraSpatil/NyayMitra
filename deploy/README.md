# Deploying NyayMitra to Azure for Students

One Ubuntu VM runs everything: Postgres, the backend (with OCR), the AI
model (llama.cpp) and Caddy (automatic HTTPS). Cloudinary stays as it is.
Phones find the server by themselves once it is published (step 6).

**Cost.** Azure for Students gives $100 a year with no card (sign up with
your `@vit.edu` email). The VM below costs about $0.05 an hour, plus about
$6 a month for its disk and IP address even when stopped. Left on 24/7 the
credit lasts about 2 months. Started only for demos and reviews (a couple
of hours a day, with the nightly auto-shutdown in step 1 as a safety net),
it lasts most of the year.

**Speed.** 2 cloud cores are slower than the laptop: a chat answer takes
about 1–3 minutes. Everything else (login, cases, uploads, OCR) is quick.

Checked end to end on 8 Dec 2026 (backend image build, migrations, demo
accounts, health check, chat through the llama.cpp container), except
Caddy's certificate, which needs the real domain.

## 1. Create the VM (Azure portal, about 10 minutes)

1. Sign up: <https://azure.microsoft.com/free/students> with your college email.
2. Portal → **Create a resource** → **Virtual machine**:
   - Resource group: new, `nyaymitra`
   - Name: `nyaymitra`, Region: **(Asia Pacific) Central India**
   - Availability options: **No infrastructure redundancy required**
   - Image: **Ubuntu Server 24.04 LTS - x64 Gen2**
   - Size: **Standard_B2as_v2** (2 vCPU, 8 GB). If it isn't offered, try
     another Indian or Southeast Asian region; student subscriptions only
     allow some.
   - Authentication: **SSH public key**, username `azureuser`, key pair
     name `nyaymitra_key` → it downloads `nyaymitra_key.pem` at the end.
     Keep that file safe.
   - Inbound ports: **SSH (22), HTTP (80), HTTPS (443)**
   - Disks: OS disk **Standard SSD**, 32 GB is enough.
3. **Review + create** → **Create** → **Download private key**.
4. When it's done: **Go to resource** → under Public IP address click the IP
   → **Configuration** → DNS name label `nyaymitra` (or any free name) →
   **Save**. Your domain is now `nyaymitra.centralindia.cloudapp.azure.com`.
5. VM → **Operations → Auto-shutdown** → On, 23:00, (UTC+05:30) → Save.
   This stops it every night so the credit lasts.

## 2. Log in to the VM (PowerShell on the laptop)

```powershell
cd $HOME\Downloads
icacls nyaymitra_key.pem /inheritance:r /grant:r "$($env:USERNAME):R"
ssh -i nyaymitra_key.pem azureuser@nyaymitra.centralindia.cloudapp.azure.com
```

Type `yes` the first time. Everything below runs on the VM.

## 3. Get the code

```bash
git clone https://github.com/mahendraSpatil/NyayMitra.git
cd NyayMitra/deploy
```

## 4. Get the AI model onto the VM (4.4 GB)

Pick one:

- **Faster: straight from Google Drive.** Ask Vedant to set
  `nyaymitra-v2.gguf` in his Drive to "Anyone with the link". `setup.sh`
  asks for the link and downloads it at datacenter speed. He can turn
  sharing off again afterwards.
- **From the laptop** (a new PowerShell window; slow on home upload):
  ```powershell
  scp -i $HOME\Downloads\nyaymitra_key.pem D:\models\nyaymitra-v2.gguf azureuser@nyaymitra.centralindia.cloudapp.azure.com:~/NyayMitra/deploy/models/
  ```
  Run `mkdir -p ~/NyayMitra/deploy/models` on the VM first.

Either way, `setup.sh` checks the file's SHA-256 against Vedant's manifest.

## 5. Run the setup

```bash
bash setup.sh
```

It asks for the domain and the three Cloudinary values (copy them from
`D:\EDI_5\backend\.env`), generates the other secrets, installs Docker,
starts everything, and creates the three demo accounts with a new random
password. The first run takes about 10 minutes. Then:

```bash
curl https://nyaymitra.centralindia.cloudapp.azure.com/health
cat demo-accounts.txt          # the demo logins
```

`"llm":true` in the health answer means the model has loaded (it takes a
minute or two after start).

## 6. Point the phones at it (laptop)

```powershell
powershell -ExecutionPolicy Bypass -File D:\EDI_5\demo\use_cloud_server.ps1 -Url https://nyaymitra.centralindia.cloudapp.azure.com
```

Installed apps pick the new address up by themselves within a minute.
From then on `start_demo.ps1` leaves phones on the cloud server while it
is up (add `-Publish` to move them back to the laptop).

For a fresh APK with the address built in: GitHub → Settings → Secrets
and variables → Actions → **Variables** → `API_BASE_URL` =
`https://nyaymitra.centralindia.cloudapp.azure.com`, then Actions →
Android APK → Run workflow.

## Day to day

| Task | How |
|---|---|
| Start for a demo | Portal → VM → **Start**; wait ~3 minutes (containers start by themselves) |
| Stop to save credit | Portal → VM → **Stop** (data stays); auto-shutdown also does it nightly |
| Update after a push | `cd ~/NyayMitra && git pull && cd deploy && docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build` |
| Backend logs | `docker compose -f docker-compose.prod.yml logs -f backend` |
| Model logs | `docker compose -f docker-compose.prod.yml logs -f llama` |
| Check credit left | Portal → search **Education** → Overview |

## Notes

- **Demo accounts.** `setup.sh` gives them a random password: the repo is
  public, so the laptop's `NyayMitra@Dev1` would let anyone in.
- **Open findings.** The study guide's findings (IDOR in confirm-upload, no
  login rate limit, NUL crash) apply here too. Fine for a demo with test
  data; fix them before real families use it.
- **Data location.** Central India keeps the database and the model in
  India. Uploaded files stay wherever your Cloudinary account stores them.
- **Size.** If chat is too slow, `Standard_B4as_v2` (4 vCPU, 16 GB) is
  about twice as fast and twice the price; set `LLAMA_THREADS=4` in
  `.env.prod`. Student subscriptions allow at most 4 cores in total.
