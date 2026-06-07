#!/usr/bin/env python3
"""
NFT Mint Quick Template — Hermes Agent
Usage: ganti CONTRACT, RPC, PK di bawah, lalu jalankan
"""

from web3 import Web3
from eth_account import Account

# ===== CONFIG =====
RPC = "https://eth-mainnet.g.alchemy.com/v2/YOUR_KEY"
CONTRACT = "0x..."
PK = "0x..."

# ===== INIT =====
w3 = Web3(Web3.HTTPProvider(RPC))
acct = Account.from_key(PK)
sender = acct.address
print(f"Wallet: {sender}")

# Cek balance
bal = w3.eth.get_balance(sender)
bal_eth = w3.from_wei(bal, 'ether')
print(f"Balance: {bal_eth} ETH")

if bal_eth == 0:
    print("❌ No ETH — fund dulu")
    exit(1)

# ===== CONFIG MINT =====
VALUE_ETH = 0           # ETH to send (0 kalo free mint)
GAS_PRICE_GWEI = 0.15   # gas price in gwei
GAS_LIMIT = 150000      # fallback gas limit

# ===== BUILD TX =====
contract_addr = Web3.to_checksum_address(CONTRACT)
value = w3.to_wei(VALUE_ETH, 'ether')
gas_price = w3.to_wei(GAS_PRICE_GWEI, 'gwei')
nonce = w3.eth.get_transaction_count(sender)

# ABI — ganti sesuai fungsi mint kontrak
abi = [{'inputs':[], 'name':'mint', 'outputs':[], 'stateMutability':'payable', 'type':'function'}]
contract = w3.eth.contract(address=contract_addr, abi=abi)

# ===== SIMULASI =====
print("Simulating...")
try:
    est = contract.functions.mint().estimate_gas({'from': sender, 'value': value})
    gas_limit = int(est * 1.3) + 5000
    print(f"Estimate OK: {est} gas → using {gas_limit}")
except Exception as e:
    print(f"⚠️ Simulation reverted: {str(e)[:100]}")
    print(f"   Using fallback gas: {GAS_LIMIT}")
    gas_limit = GAS_LIMIT

# ===== HITUNG BIAYA =====
gas_cost_eth = gas_limit * gas_price / 1e18
total_cost_eth = gas_cost_eth + (value / 1e18)
total_cost_usd = total_cost_eth * 1850  # asumsi ETH $1850
print(f"Gas: {gas_cost_eth:.6f} ETH | Total: {total_cost_usd:.3f} USD")

# ===== KIRIM TX =====
print("Sending transaction...")
tx = contract.functions.mint().build_transaction({
    'from': sender,
    'value': value,
    'nonce': nonce,
    'gas': gas_limit,
    'gasPrice': gas_price,
})

signed = acct.sign_transaction(tx)
tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
print(f"Tx sent: {tx_hash.hex()}")

# ===== TUNGGU RECEIPT =====
print("Waiting for confirmation...")
receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)

if receipt['status'] == 1:
    print(f"✅ MINT SUCCESS!")
    print(f"   Gas used: {receipt['gasUsed']}")
    print(f"   Block: {receipt['blockNumber']}")
    
    # Parse token ID dari Transfer event
    for log in receipt['logs']:
        if log['topics'][0].hex() == '0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef':
            token_id = int(log['topics'][3].hex(), 16)
            print(f"   Token ID: {token_id}")
else:
    print("❌ MINT FAILED")
