#!/usr/bin/env python3
"""
NFT Auto Mint — web3.py-based mass/single minter for Ethereum Mainnet.

Usage:
  python3 nft_auto_mint.py single --contract 0x... --abi '...' --value 0.001
  python3 nft_auto_mint.py mass   --contract 0x... --abi '...' --value 0.001 --count 10
  python3 nft_auto_mint.py single --contract 0x... --abi '...' --value 0.001 --dry-run
"""

import argparse
import json
import os
import sys
import time
from typing import Any, Optional

from web3 import Web3
from web3.exceptions import ContractLogicError, TransactionNotFound
from web3.types import TxReceipt

# ── Helpers ──────────────────────────────────────────────────────────────────

GAS_MULTIPLIER = 1.2  # 20% buffer
RETRY_LIMIT = 2
CONFIRMATION_WAIT = 15  # seconds between poll
CONFIRMATION_TIMEOUT = 120  # max wait for tx


def _load_env() -> tuple[str, str]:
    pk = os.environ.get("PRIVATE_KEY")
    rpc = os.environ.get("ALCHEMY_RPC")
    if not pk or not rpc:
        print("❌ ERROR: Both PRIVATE_KEY and ALCHEMY_RPC must be set.", file=sys.stderr)
        print("   export PRIVATE_KEY=0x...", file=sys.stderr)
        print("   export ALCHEMY_RPC=https://eth-mainnet.g.alchemy.com/v2/...", file=sys.stderr)
        sys.exit(1)
    return pk.strip(), rpc.strip()


def _load_abi(raw: str) -> list[dict]:
    if raw.startswith("file:"):
        path = raw[5:]
        if not os.path.isfile(path):
            print(f"❌ ABI file not found: {path}", file=sys.stderr)
            sys.exit(1)
        with open(path) as f:
            return json.load(f)
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        print("❌ ABI is not valid JSON. Use inline JSON or 'file:/path/to/abi.json'.", file=sys.stderr)
        sys.exit(1)


def _find_mint_fn(abi: list[dict]) -> Optional[dict]:
    candidates = ["mint", "publicmint", "safemint", "claim", "mintnft", "minttoken", "purchase", "buy", "mintdino", "mintegg", "mintnft"]
    for entry in abi:
        if entry.get("type") != "function":
            continue
        name = entry.get("name", "").lower()
        if name in candidates and entry.get("stateMutability") == "payable":
            return entry
    return None


def _wei(val_eth: str | float) -> int:
    return Web3.to_wei(val_eth, "ether")


def _format_receipt(receipt: TxReceipt) -> str:
    status = "✅ Success" if receipt.get("status") == 1 else "❌ Failed"
    gas_used = receipt.get("gasUsed", 0)
    effective_gas = receipt.get("effectiveGasPrice", 0)
    fee_eth = Web3.from_wei(gas_used * effective_gas, "ether")
    return (
        f"  Tx Hash:    {receipt['transactionHash'].hex()}\n"
        f"  Block #:    {receipt.get('blockNumber', 'N/A')}\n"
        f"  Status:     {status}\n"
        f"  Gas Used:   {gas_used:,}\n"
        f"  Gas Price:  {Web3.from_wei(effective_gas, 'gwei'):.2f} gwei\n"
        f"  Fee:        {fee_eth:.6f} ETH\n"
        f"  Logs:       {len(receipt.get('logs', []))}"
    )


def _wait_for_receipt(w3: Web3, tx_hash: str, timeout: int = CONFIRMATION_TIMEOUT) -> TxReceipt:
    print(f"⏳ Waiting for tx to be mined...")
    elapsed = 0
    while elapsed < timeout:
        try:
            receipt = w3.eth.get_transaction_receipt(tx_hash)
            if receipt and receipt.get("blockNumber") is not None:
                return receipt
        except TransactionNotFound:
            pass
        time.sleep(CONFIRMATION_WAIT)
        elapsed += CONFIRMATION_WAIT
    raise TimeoutError(f"Tx {tx_hash} not confirmed within {timeout}s")


# ── Core mint logic ──────────────────────────────────────────────────────────

def _build_and_send(
    w3: Web3,
    account: Any,
    contract: Any,
    mint_fn_name: str,
    value_wei: int,
    to_addr: str,
    gas_multiplier: float,
    priority_fee_gwei: Optional[float] = None,
    dry_run: bool = False,
) -> dict:
    """Build, estimate, sign, and send a single mint tx. Returns receipt dict or dry-run info."""
    nonce = w3.eth.get_transaction_count(account.address)

    # Build tx
    func = getattr(contract.functions, mint_fn_name)
    tx = func().build_transaction({
        "from": account.address,
        "value": value_wei,
        "nonce": nonce,
        "chainId": w3.eth.chain_id,
    })

    # Gas estimation + buffer
    try:
        est = w3.eth.estimate_gas(tx)
        tx["gas"] = int(est * gas_multiplier)
        print(f"  ⛽ Estimated gas: {est:,} → buffered: {tx['gas']:,}")
    except ContractLogicError as e:
        print(f"  ⚠️  Gas estimation failed (revert): {e}", file=sys.stderr)
        # fallback: use a generous default
        tx["gas"] = 300_000
        print(f"  ⚠️  Using fallback gas: {tx['gas']:,}")
    except Exception as e:
        print(f"  ⚠️  Gas estimation error: {e}", file=sys.stderr)
        tx["gas"] = 300_000
        print(f"  ⚠️  Using fallback gas: {tx['gas']:,}")

    # Gas pricing
    base_fee = w3.eth.get_block("pending").get("baseFeePerGas", 0)
    if priority_fee_gwei is not None:
        priority = Web3.to_wei(priority_fee_gwei, "gwei")
    else:
        priority = w3.eth.max_priority_fee
    max_fee = base_fee * 2 + priority
    tx["maxFeePerGas"] = max_fee
    tx["maxPriorityFeePerGas"] = priority

    # Dry run
    if dry_run:
        total_cost_eth = Web3.from_wei(tx["gas"] * max_fee + value_wei, "ether")
        return {
            "dry_run": True,
            "from": account.address,
            "to": to_addr,
            "value_eth": Web3.from_wei(value_wei, "ether"),
            "estimated_gas": tx["gas"],
            "max_fee_gwei": Web3.from_wei(max_fee, "gwei"),
            "priority_fee_gwei": Web3.from_wei(priority, "gwei"),
            "total_max_cost_eth": total_cost_eth,
            "nonce": nonce,
        }

    # Sign & send
    signed = account.sign_transaction(tx)
    tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
    tx_hash_hex = tx_hash.hex()
    print(f"  📤 Tx sent: {tx_hash_hex}")

    receipt = _wait_for_receipt(w3, tx_hash_hex)
    return receipt


def _check_balance(w3: Web3, account: Any, needed_wei: int) -> bool:
    balance = w3.eth.get_balance(account.address)
    if balance < needed_wei:
        needed_eth = Web3.from_wei(needed_wei, "ether")
        bal_eth = Web3.from_wei(balance, "ether")
        print(f"  ❌ Insufficient balance: {bal_eth:.6f} ETH available, {needed_eth:.6f} ETH needed", file=sys.stderr)
        return False
    return True


# ── CLI ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="NFT Auto Mint — web3.py minter")
    sub = parser.add_subparsers(dest="mode", required=True)

    # Single
    p_single = sub.add_parser("single", help="Single mint")
    p_single.add_argument("--contract", required=True)
    p_single.add_argument("--abi", required=True)
    p_single.add_argument("--value", type=float, default=0.0)
    p_single.add_argument("--to", default=None)
    p_single.add_argument("--dry-run", action="store_true")
    p_single.add_argument("--gas-multiplier", type=float, default=GAS_MULTIPLIER)
    p_single.add_argument("--priority-fee", type=float, default=None)

    # Mass
    p_mass = sub.add_parser("mass", help="Mass mint (N times)")
    p_mass.add_argument("--contract", required=True)
    p_mass.add_argument("--abi", required=True)
    p_mass.add_argument("--value", type=float, default=0.0)
    p_mass.add_argument("--count", type=int, default=5)
    p_mass.add_argument("--to", default=None)
    p_mass.add_argument("--gas-multiplier", type=float, default=GAS_MULTIPLIER)
    p_mass.add_argument("--priority-fee", type=float, default=None)

    args = parser.parse_args()

    # ── Init ────────────────────────────────────────────────────────────────
    pk, rpc = _load_env()
    w3 = Web3(Web3.HTTPProvider(rpc))

    if not w3.is_connected():
        print("❌ Cannot connect to RPC. Check ALCHEMY_RPC.", file=sys.stderr)
        sys.exit(1)

    account = w3.eth.account.from_key(pk)
    abi = _load_abi(args.abi)
    mint_fn = _find_mint_fn(abi)

    if not mint_fn:
        print("❌ No payable mint function found in ABI.", file=sys.stderr)
        print("   Looking for: mint, publicMint, safeMint, claim, mintNFT, mintToken, purchase, buy", file=sys.stderr)
        print("   Ensure the ABI has a payable function with one of these names.", file=sys.stderr)
        sys.exit(1)

    mint_fn_name = mint_fn["name"]
    mint_fn_inputs = mint_fn.get("inputs", [])
    print(f"  Mint Function:   {mint_fn_name}()")
    if mint_fn_inputs:
        print(f"  Mint Params:     {[p.get('name','?')+':'+p.get('type','?') for p in mint_fn_inputs]}")
    value_wei = _wei(args.value)
    chain_id = w3.eth.chain_id

    contract = w3.eth.contract(address=Web3.to_checksum_address(args.contract), abi=abi)

    print(f"\n{'='*55}")
    print(f"  🖼  NFT Auto Mint — {args.mode.upper()}")
    print(f"{'='*55}")
    print(f"  Chain ID:        {chain_id}")
    print(f"  Wallet:          {account.address}")
    print(f"  Contract:        {args.contract}")
    print(f"  Mint Function:   {mint_fn_name}()")
    print(f"  Mint Value:      {args.value} ETH")
    print(f"  Recipient:       {to_addr}")
    if args.mode == "mass":
        print(f"  Count:           {args.count}x")
    print(f"{'='*55}\n")

    # ── Single ──────────────────────────────────────────────────────────────
    if args.mode == "single":
        if not args.dry_run:
            total_needed = value_wei + (300_000 * w3.eth.max_priority_fee * 2)  # rough
            if not _check_balance(w3, account, total_needed):
                sys.exit(1)

        result = _build_and_send(
            w3, account, contract, mint_fn_name, value_wei, to_addr,
            args.gas_multiplier, args.priority_fee, dry_run=args.dry_run,
        )

        if args.dry_run:
            print("── DRY RUN ──")
            print(f"  From:            {result['from']}")
            print(f"  To:              {result['to']}")
            print(f"  Value:           {result['value_eth']:.6f} ETH")
            print(f"  Estimated Gas:   {result['estimated_gas']:,}")
            print(f"  Max Fee:         {result['max_fee_gwei']:.2f} gwei")
            print(f"  Priority Fee:    {result['priority_fee_gwei']:.2f} gwei")
            print(f"  Max Total Cost:  {result['total_max_cost_eth']:.6f} ETH")
            print(f"  Nonce:           {result['nonce']}")
            print("  ✅ Dry run complete — no tx sent.")
        else:
            print("── Receipt ──")
            print(_format_receipt(result))

    # ── Mass ────────────────────────────────────────────────────────────────
    elif args.mode == "mass":
        single_total_needed = value_wei + (300_000 * w3.eth.max_priority_fee * 2)
        total_needed = single_total_needed * args.count
        if not _check_balance(w3, account, total_needed):
            sys.exit(1)

        success = 0
        fail = 0
        for i in range(1, args.count + 1):
            print(f"\n── Mint #{i}/{args.count} ──")
            try:
                receipt = _build_and_send(
                    w3, account, contract, mint_fn_name, value_wei, to_addr,
                    args.gas_multiplier, args.priority_fee,
                )
                print(_format_receipt(receipt))
                if receipt.get("status") == 1:
                    success += 1
                else:
                    fail += 1
            except Exception as e:
                print(f"  ❌ Mint #{i} failed: {e}", file=sys.stderr)
                fail += 1

        print(f"\n{'='*40}")
        print(f"  Mass Mint Complete: {success} ✅ / {fail} ❌")
        print(f"{'='*40}")


if __name__ == "__main__":
    main()
