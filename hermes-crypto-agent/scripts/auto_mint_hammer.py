#!/usr/bin/env python3
"""Auto-mint hammer script — poll contract sampai mint open, lalu fire tx.

Cara pakai:
  1. Ganti CONTRACT, QUANTITY, VALUE_ETH
  2. Pastiin PRIVATE_KEY di config.yaml
  3. Jalankan: python3 auto_mint_hammer.py
"""

import os, sys, time, datetime
from web3 import Web3
from eth_utils import keccak

# === CONFIG ===
CONTRACT = '0x...'        # ganti
RPC_URL = os.environ.get('ALCHEMY_RPC', 'https://eth-mainnet.g.alchemy.com/v2/YOUR_KEY')
QUANTITY = 1              # jumlah NFT
VALUE_ETH = 0.0           # mint price ETH (0 kalo free)

w3 = Web3(Web3.HTTPProvider(RPC_URL))
assert w3.is_connected(), 'RPC not connected'

import yaml
with open('/root/.hermes/config.yaml') as f:
    PK = yaml.safe_load(f)['PRIVATE_KEY']
acct = w3.eth.account.from_key(PK)
wallet = acct.address
addr = w3.to_checksum_address(CONTRACT)

# === PRE-FLIGHT ===
chain_id = w3.eth.chain_id
nonce = w3.eth.get_transaction_count(wallet)
gas_price = w3.eth.gas_price
bal = w3.eth.get_balance(wallet)

print(f'Wallet {wallet[:10]}.. | {w3.from_wei(bal, "ether"):.4f} ETH | Gas {w3.from_wei(gas_price, "gwei"):.4f} gwei')
print('Polling tiap 3s...')

# === HAMMER ===
# Coba beberapa fungsi mint
fungs_to_try = [
    {'name': 'publicMint(address,uint256)', 'data': '0xce6df2b9' + wallet[2:].zfill(64) + QUANTITY.to_bytes(32, 'big').hex(), 'value': w3.to_wei(VALUE_ETH, 'ether')},
    {'name': 'mintPublic(uint256)', 'data': '0xefd0cbf9' + QUANTITY.to_bytes(32, 'big').hex(), 'value': w3.to_wei(VALUE_ETH, 'ether')},
    {'name': 'mint(uint256)', 'data': '0x1249c58b' + QUANTITY.to_bytes(32, 'big').hex(), 'value': w3.to_wei(VALUE_ETH, 'ether')},
]

poll_count = 0
while True:
    now = time.time()
    if poll_count % 10 == 0:
        nonce = w3.eth.get_transaction_count(wallet)
        gas_price = w3.eth.gas_price

    for fn in fungs_to_try:
        try:
            w3.eth.call({'from': wallet, 'to': addr, 'data': fn['data'], 'value': fn['value']})
            # Mint OPEN!
            gas_est = w3.eth.estimate_gas({'from': wallet, 'to': addr, 'data': fn['data'], 'value': fn['value']})
            tx = {
                'from': wallet, 'to': addr,
                'data': fn['data'], 'value': fn['value'],
                'nonce': nonce, 'gas': int(gas_est * 1.3),
                'gasPrice': gas_price, 'chainId': chain_id,
            }
            signed = w3.eth.account.sign_transaction(tx, PK)
            tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
            print(f'TX sent: {tx_hash.hex()}')
            receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)
            if receipt['status'] == 1:
                cost = receipt['gasUsed'] * tx['gasPrice']
                print(f'✅ SUKSES! {QUANTITY} NFT minted | Gas {receipt["gasUsed"]} | Cost {w3.from_wei(cost, "ether"):.6f} ETH')
                print(f'🔗 https://etherscan.io/tx/{tx_hash.hex()}')
            else:
                print('❌ TX failed')
            sys.exit(0)
        except:
            pass

    poll_count += 1
    time.sleep(3)
