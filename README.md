# 🎯 Hermes NFT Minting Skills

Skill pack lengkap untuk **Hermes Agent** — NFT auto-minting, wallet management, batch operations, OpenSea FCFS allowlist, dan pattern NFT terbaru.

> 🔥 **Auto-mint NFT gratis dengan multi-wallet, gas minimal, dan anti-bot pattern**

---

## 📦 Skills Included

| Skill | Deskripsi |
|-------|-----------|
| [`nft-auto-mint`](nft-auto-mint/) | NFT auto-minting lengkap: deteksi kontrak, ABI fetch, simulasi, mint (Thirdweb/Seadrop/Custom ERC-721), commit-reveal, signature-gated, OpenSea FCFS allowlist, multi-wallet, gas optimization |
| [`hermes-crypto-agent`](hermes-crypto-agent/) | Multi-chain crypto toolkit: NFT swap/buy/sell, token sniping, bridge, DeFi, airdrop automation, wallet manager, MEV protection |
| [`universal-minter`](universal-minter/) | Universal one-shot minter: OpenSea URL → contract → auto-detect mint function → gas auto → mint. Support OpenSea, Manifold, Zora, Seadrop |
| [`web3-ops`](web3-ops/) | Web3 operation patterns: RPC fallback, wallet generation, nonce management, gas optimization, airdrop checker, batch minting, Solana support |
| [`batch-ops`](batch-ops/) | Parallel execution engine: p-limit, semaphore, worker pools, rate-limit aware, resume-from-failure, progress tracking |

---

## 🚀 Quick Start

### 1. Install di Hermes Agent

```bash
# Via skill tap (recommended)
hermes skills tap add https://github.com/arshaka666/nft-minting-skills

# Install skill yang diinginkan
hermes skills install nft-auto-mint
hermes skills install universal-minter
hermes skills install web3-ops
```

### 2. Setup Environment

```bash
export PRIVATE_KEY=0x... # Wallet private key
export RPC_ETH=https://eth.llamarpc.com
```

### 3. Example: Mint NFT gratis

```python
from web3 import Web3
from eth_account import Account

w3 = Web3(Web3.HTTPProvider("https://eth.llamarpc.com"))
acct = Account.from_key("0x...")

contract = w3.eth.contract(
    address=Web3.to_checksum_address("0xCONTRACT"),
    abi=[{"inputs":[],"name":"mint","outputs":[],"stateMutability":"payable","type":"function"}]
)

tx = contract.functions.mint().build_transaction({
    'from': acct.address,
    'nonce': w3.eth.get_transaction_count(acct.address),
    'gas': 150000,
    'gasPrice': w3.to_wei(0.2, 'gwei'),
})
signed = acct.sign_transaction(tx)
tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
receipt = w3.eth.wait_for_transaction_receipt(tx_hash)
print(f"✅ Mint success! Gas: {receipt['gasUsed']}")
```

---

## 🔥 Highlight: OpenSea FCFS Allowlist Mint

Repo ini punya **OpenSea FCFS allowlist bot reference** — hasil reverse engineering dari @Zun2025:

- **SIWE auth** ke OpenSea internal GraphQL
- **Batch GraphQL field aliasing** — 50+ wallet dalam 1 HTTP request
- **mintSigned()** pattern dengan salt + signature dari server OpenSea
- **Rust architecture** dengan libsecp256k1 C FFI (~1.8× faster signing)

👉 Buka [`nft-auto-mint/references/opensea-allowlist-fcfs-bot.md`](nft-auto-mint/references/opensea-allowlist-fcfs-bot.md)

---

## 📚 Pattern yang Dicover

| Pattern | Referensi |
|---------|-----------|
| Thirdweb DropERC721 `claim()` | `nft-auto-mint/templates/mint-claim-thirdweb.js` |
| OpenSea Seadrop `mintSeaDrop()` | `nft-auto-mint/templates/mint-seadrop.js` |
| Custom ERC-721 `mint()` | `nft-auto-mint/templates/mint-simple.js` |
| Block-limit + priority bidding | `nft-auto-mint/templates/mint-with-retry.js` |
| Commit-Reveal free mints | `nft-auto-mint/references/commit-reveal-free-mints.md` |
| Token-gated pass relay | `nft-auto-mint/references/token-gated-pass-relay-free-mints.md` |
| Free-per-wallet quota mint | `nft-auto-mint/references/free-quota-mint-consolidation.md` |
| ERC721C one-free-per-block race | `nft-auto-mint/references/erc721c-one-free-mint-per-block.md` |
| Multi-wallet consolidation | `nft-auto-mint/references/mirror-multiwallet-mint-consolidation.md` |
| Backend-authorized signature mints | `nft-auto-mint/SKILL.md` (Turnstile pattern) |
| Dice roll + commit pattern | `nft-auto-mint/references/commit-dice-signature-mint.md` |

---

## 🛠 Requirements

- **Hermes Agent** (https://hermes-agent.nousresearch.com)
- **Python 3.10+** dengan `web3.py`, `eth-account`
- **Node.js 18+** dengan `ethers.js v6` (untuk JS templates)
- **RPC endpoint** (public: `https://ethereum.publicnode.com`)

---

## 📁 Repo Structure

```
nft-minting-skills/
├── README.md
├── nft-auto-mint/               # Main NFT auto-mint skill
│   ├── SKILL.md                 # Full workflow + pitfall docs
│   ├── references/              # 26 reference files (26 patterns)
│   ├── templates/               # 4 ready-to-run mint templates
│   └── scripts/                 # Python mint scripts
├── hermes-crypto-agent/         # Full crypto agent (NFT + DeFi + swap)
│   ├── SKILL.md
│   ├── references/              # 16 reference files
│   └── scripts/                 # 15 operation scripts
├── universal-minter/            # One-shot universal NFT minter
├── web3-ops/                    # Web3 operational patterns
├── batch-ops/                   # Parallel batch execution engine
└── wallet-manager/              # Wallet generation & management
```

---

## ⚠️ Disclaimer

- **Gas cost tetap ada** — free mint di Ethereum mainnet tetap kena gas (~$0.02–$0.15 per tx)
- **Cek saldo wallet dulu** sebelum mint — pastikan ada cukup ETH untuk gas
- **Gunakan RPC yang reliable** — public RPC bisa rate-limit
- **Test dengan simulasi dulu** — jangan langsung broadcast tanpa `eth_call` sim
- **Turnstile / CAPTCHA** — beberapa signature-gated mint butuh user solve captcha manual

---

## 📜 License

MIT — bebas dipake, dimodif, disebarluaskan.

---

Made with ❤️ by [@arshaka666](https://github.com/arshaka666)
