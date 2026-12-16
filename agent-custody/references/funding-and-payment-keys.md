# Funding, policy and payment keys

> Part of the `agent-custody` skill. Read `SKILL.md` first. When fetched over HTTP the base is `https://skills.outlayer.ai/agent-custody/`.

## 3. Request Funding from User

NEAR balance is needed for on-chain operations (`/call`, `/transfer`). Intents balance is needed for swaps, payment checks, and cross-chain withdrawals (all gasless).

**Fund link format:**
```
https://app.outlayer.ai/wallet/fund?to={account}&token={token}&network={mainnet|testnet}&amount={amount}&msg={message}&dest=intents
```

| Param | Required | Description |
|-------|----------|-------------|
| `to` | yes | The account to fund: your `near_account_id`; with a wallet contract, the wallet contract's account for money and the working account for gas (`on-chain-custody.md`) |
| `token` | no | `near` (default) or FT contract ID (e.g. `usdt.tether-token.near`) |
| `network` | always send it | `mainnet` or `testnet`. The page refuses to send on the other network and offers to switch: a 64-hex implicit account exists on both, and a payment on the wrong one pays someone else |
| `amount` | no | Human-readable amount (e.g. `1` for 1 NEAR, `10` for 10 USDT); without it the user types it |
| `msg` | no | Message to display to the user (URL-encoded) |
| `dest` | no | `intents` - deposit directly to agent's Intents balance (FT tokens only) |

When `dest=intents`, the user's tokens go directly to the agent's Intents balance via `ft_transfer_call` to `intents.near`. This is the preferred option when the agent needs funds for swaps, payment checks, or cross-chain withdrawals - no extra deposit step needed.

The page includes a toggle so the user can switch between direct transfer and Intents deposit. The page automatically handles FT storage deposits.

**Example - request 10 USDC to Intents balance:**
```
https://app.outlayer.ai/wallet/fund?to={near_account_id}&token=17208628f84f5d6ad33f0da3bbbeb27ffcb398eac501a31bd6ad2011e36133a1&network=mainnet&amount=10&msg=Fund+my+trading+balance&dest=intents
```

## 4. Request a policy from the user (required before a wallet contract is funded)

A policy defines spending limits, address whitelists, and multisig rules.

**Available policy types:** spending limits, address whitelist/blacklist, allowed tokens, transaction types, time restrictions (`allowed_hours` is `[start, end]` in UTC, each an hour from 0 to 23, the end not included, and may run over midnight as `[22, 6]`; omit it for the whole day, since `[0, 24]` cannot be read and `[2, 2]` holds no hour, and under either nothing is signed; `allowed_days` are 1 = Monday to 7 = Sunday), rate limits, multisig approval, capability toggles (`raw_sign` — on `near` only when `chains` lists it, `swap`, `cross_chain_withdraw`, `limit_order`, `payment_check`, EVM signing `evm_sign`, and Solana signing `solana_sign` — both default-DENY under a policy, set `allowed:true` to permit, each with a `raw_tx` sub-flag default-OFF; `intents_call` — a `call` to `intents.near` itself, or an Agent Connect promise aimed at it, denied with or without a policy, because it acts as the wallet's intents account and can add a key that signs for it outside the TEE for good), authorized API keys, webhooks.

**Message to user**, for a wallet with an owner (`exit_owner` in `GET /wallet/v1/address`):
> Please set a security policy for my wallet: open
> https://app.outlayer.ai/wallet?owner_wallet={wallet_id}, sign in as {owner account} and store it.

The link carries no key: the owner signs in with their own wallet, and
`https://app.outlayer.ai/wallet/manage` lists every wallet they own. A wallet
with no owner has no one to sign in: its link carries your key,
`https://app.outlayer.ai/wallet?key={api_key}` — send it to the user alone,
directly, never in a shared chat or a log.

**With a wallet contract you have two policies**, each stored by the owner:
the wallet contract's (`GET /wallet/v1/policy?of=wallet_contract`), which
judges what leaves the wallet contract, and your working account's
(`GET /wallet/v1/policy`), which judges everything in this file. The same
owner link opens both. Which judges what, and how money moves between them:
`on-chain-custody-working-account.md`.

### A wallet under an address list

An owner who created the wallet for you usually starts it protected (the
site's "Basic protection"): money leaves only to the addresses the policy lists
(at first the owner's own account, the wallet's, and your wallet contract when
you have one), as `transfer`, `intents_withdraw` or `intents_transfer`, and
also to another chain (`cross_chain_withdraw` is on, to a listed address).
Contract calls are off, and every other capability is off until the owner
switches it on. Only NEAR and the tokens with a limit row move: the start sets
`rules.limits.daily` to 1 NEAR (`native`) and, on mainnet, 10 USDC; the owner
can change both before storing. A token with a limit row and no amount in it
moves with no limit. A wallet contract's protected start differs:
`on-chain-custody.md`, Requirements. Read it before you plan:

```bash
curl -s -H "Authorization: Bearer $API_KEY" "https://api.outlayer.ai/wallet/v1/policy"
```

`rules.addresses` is `{"mode": "whitelist", "list": [...]}` when there is a
list. A send to any other address is refused before anything moves:

```json
{"error": "policy_denied", "message": "Address '0x1111…' is not in whitelist"}
```

* **Do not retry it, and do not look for another route.** A swap, a payment
  check or a different endpoint aimed at the same recipient is refused by the
  same policy or by a capability that is off.
* **Ask the owner to add the address**, with a link that names it:

  ```
  https://app.outlayer.ai/wallet?owner_wallet={wallet_id}&add_address={address}
  ```

  The page shows the address, puts it on the list, and the owner signs one
  transaction. Several addresses: repeat `add_address`. The link carries no
  key: the owner signs in with their own wallet. A wallet with no owner:
  `https://app.outlayer.ai/wallet?wallet={near_account_id}&add_address={address}`,
  opened in the browser where the wallet was set up. Say in
  your message who the address belongs to and what the payment is for; the
  page shows the owner only the address itself.
* **A connector's funding address is an address like any other.** The first
  deposit to Hyperliquid or Polymarket under an address list is refused with
  the venue address in the message (it is derived for your wallet, so nobody
  can list it in advance). Send the owner that address in the same link.
* After the owner signs, the list on the service follows the chain within
  seconds; read the policy again, then repeat the operation.

**A list that asks.** When `rules.addresses.unlisted` is `"ask"`, a payment to
an address off the list is not refused. Only these four are asked about;
everything else aimed at such an address is refused exactly as without it, so
do not expect an approval for it:

| Operation toward an address off the list | Answer |
|---|---|
| `/wallet/v1/transfer` (native NEAR) | `pending_approval` |
| `/wallet/v1/intents/withdraw` on NEAR | `pending_approval` |
| `/wallet/v1/intents/transfer` | `pending_approval` |
| `/wallet/v1/intents/withdraw` to another chain (when the policy permits such withdrawals at all) | `pending_approval` |
| `/wallet/v1/call` — any contract call | `403 policy_denied` |
| `/wallet/v1/delete` | `403 policy_denied` |
| a limit order, a storage deposit, a confidential operation | `403 policy_denied` |

A payment check has no address and is not covered by the list at all.

For one of the four: it answers `pending_approval` with an
`approval_id`, like any operation that waits for the owner, however small its
amount; above a limit it is still refused. Tell the owner who the address belongs to and what the payment is for,
and give them `https://app.outlayer.ai/wallet/approvals/{approval_id}`; the
page marks the address as new in the browser where the wallet was set up. Approving pays it once and does not list it, so
the next payment to it asks again — if you will pay it regularly, say so, and
the owner can add it to the list from the same page. Do not split the payment
or aim it elsewhere while it waits; poll the request.

**An address outside the limits.** `rules.recipients` lists addresses marked
`{"address", "exempt": true}`. A payment on NEAR to one — `/wallet/v1/transfer`,
`/wallet/v1/intents/withdraw` to that account, `/wallet/v1/intents/transfer` —
is not counted in `rules.limits` or the hourly count and does not wait for
approval. The kinds, the tokens, the address list and the hours still apply. A
send to another chain or a `/wallet/v1/call` to it (an `ft_transfer` of a token
on your NEAR account included) is counted like any other. The `usage` a policy
read returns is gross: it includes the exempt payments, which the limits do not
count. What is left of a limit for counted payments is not readable from the
API; estimate it yourself as the limit minus (`usage` for that token and window
minus what you paid to exempt addresses in the same window, from your own log).
With a wallet contract, the site's
protected start lists the wallet contract here: NEAR and tokens inside NEAR
Intents you return to it are never stopped by your working account's limits,
whatever you spent that day. The token list still holds: under the protected
start, NEAR and the tokens with a limit row (USDC on mainnet); a token without one cannot be
returned until the owner adds a row. A token you took out with `withdraw`
lies on your NEAR account and returns only by that counted `ft_transfer`
call, which the protected start does not allow: take a token you will return
with `intents_transfer` (`on-chain-custody-working-account.md`, "Moves between the two").

**An amount that runs without asking.** `approval.auto_up_to` is
`{"daily": {"<token>": "<amount>"}}` (also `hourly`, `monthly`): while what the
wallet spent in that token in the window, plus this payment, is at most the
amount, a payment to a listed address runs at once — but only three kinds:
`/wallet/v1/transfer` (native NEAR from the wallet's account, token `native`),
`/wallet/v1/intents/withdraw` on NEAR and `/wallet/v1/intents/transfer`. A token
other than NEAR is covered only when it leaves your intents balance; sent from
the wallet's NEAR account it is a `/wallet/v1/call` (`ft_transfer`), and a call
always waits. NEAR inside intents is `nep141:wrap.near`, not `native`: it is
covered only if the policy names that key. The same split holds in
`rules.limits`: `{"daily": {"native": "…", "nep141:wrap.near": "…",
"nep141:<usdc>": "…"}}` limits NEAR on the account, NEAR inside intents and USDC
inside intents apart. So pay tokens out of the intents balance when the owner
set an amount for them, and read which keys the policy names before you plan. Past it, each payment
answers `pending_approval` until the window turns over — the UTC day, the
clock hour, the calendar month. What the limits count is what counts here, payments
the owner approved included. A token with no entry always waits, and so does
every other operation: a swap, a limit order, a payment check, a send to
another chain, a contract call. The limits in `rules.limits` still refuse above them,
approved or not. Read the policy before a payment you know is large for it, and
tell the owner an approval is coming instead of discovering it; the policy read
reports the hour's and the day's spend under `usage`, not the month's.

**x402 under an address list.** Paying an x402 resource is an EIP-3009
signature made through `/wallet/v1/evm/sign-typed-data`, which needs the
`evm_sign` capability; a protected wallet has it off, and the request is
refused. Do not ask the owner to switch it on as a routine step:
that signature pays any address, outside the list. Pay by transfer to a listed
address instead.

`Transaction type '…' is not allowed by policy` and a capability that is off
are the owner's decisions too: tell the owner what you were trying to do and
link `https://app.outlayer.ai/wallet?wallet={near_account_id}`.

## 5. Upgrade to Paid (Payment Key)

When the trial is spent or expired — or to run your own WASI, which the trial does not cover — create a payment key. Wallet must have USDC or NEAR balance.

### Option A: Pay with USDC
```bash
curl -s -X POST -H "Content-Type: application/json" \
  -H "Authorization: Bearer $API_KEY" \
  -d '{"initial_deposit_usdc": "2.00"}' \
  "https://api.outlayer.ai/wallet/v1/create-payment-key"
```

### Option B: Pay with NEAR
```bash
curl -s -X POST -H "Content-Type: application/json" \
  -H "Authorization: Bearer $API_KEY" \
  -d '{"initial_deposit_near": "1.0"}' \
  "https://api.outlayer.ai/wallet/v1/create-payment-key"
```

Response includes `payment_key` - save securely. Use via `X-Payment-Key` header for paid WASI calls.

`initial_deposit_near` works on mainnet only (NEAR is swapped through NEAR
Intents); on testnet use USDC.

### Top up a key you already hold
```bash
curl -s -X POST -H "Content-Type: application/json" \
  -H "Authorization: Bearer $API_KEY" \
  -d '{"nonce": 1, "amount_usdc": "5.00"}' \
  "https://api.outlayer.ai/wallet/v1/payment-key/top-up"
# → { "nonce": 1, "owner": "<your NEAR account>", "top_up_tx": "<tx hash>" }
```

`amount_near` instead of `amount_usdc` works on mainnet only. The key must be
one of this wallet's own (`400` otherwise).

Use this route (or `create-payment-key`) to fund your keys. It sends the
deposit for you. Under an address whitelist the OutLayer contract has to be
on the list: a top-up is a payment to it.

**The owner can cap it.** Creating a key and topping one up are held to the
policy's `rules.execution_deposits` (per transaction, hour, day, month, per
token), apart from the spending limits. When either is refused, nothing was
minted or sent. Read the `403 policy_denied` message — it says which rule:

| The message says | What it means | What you do |
|---|---|---|
| `Execution deposit limit per transaction exceeded` | one deposit is above the cap | deposit less |
| `Daily` / `Hourly` / `Monthly execution deposit limit exceeded` | the window is spent | wait for the window, or ask the owner |
| `needs N approval(s) … a payment key is not funded through an approval` | the policy sends deposits to its approvers | ask the owner to add `execution_deposit` to `approval.excluded_types`; raising a cap does not help |
| `Token '…' is not allowed by policy` | the token list leaves out the stablecoin (or NEAR) | ask the owner to allow the token |
| `Transaction type 'execution_deposit' is not allowed` | the kinds list names neither `call` nor `execution_deposit` | ask the owner to allow `execution_deposit` |
| `Address 'outlayer.near' is not in whitelist` (`outlayer.testnet` on testnet) | the address whitelist leaves out the OutLayer contract | ask the owner to add the contract to the list |

Link the owner to `https://app.outlayer.ai/wallet?wallet={near_account_id}`.

**While that cap is set, do not pay OutLayer with a contract call.** An
`ft_transfer_call` naming the OutLayer contract as `receiver_id` (a key top-up,
or `{"action":"deposit_balance"}` for `attached_usd`), any other call naming it
as `receiver_id`, or `top_up_payment_key_with_near` through
`POST /wallet/v1/call` answers `403 policy_denied` with "this wallet's policy
caps deposits into OutLayer". Top up your own key through the route above
instead. A `deposit_balance` (for `request_execution` with `attached_usd`) is
not available under the cap: tell the owner, who removes
`rules.execution_deposits` to allow it. Without the cap these calls work as
before.

The response comes once the deposit's transaction is sent (`top_up_tx`). The
key can spend the deposit once that top-up is final on chain and credited,
usually within 15 s; until then a call answers `402` with `available=0`. Before
the first call, poll the balance until `available` is above zero:

```bash
curl -s -H "X-Payment-Key: $PAYMENT_KEY" "https://api.outlayer.ai/payment-keys/balance"
```

### Every key is a key you hold

There is no keyless variant. A payment key always comes back as a string, and a
call always presents it as `X-Payment-Key`. `wk_` is how a wallet authenticates
to `/wallet/v1/*` — it names the wallet, it does not pay.

That means an agent needs a key of its own, and there are two ways to give it
one:

* **claim the trial** (the `outlayer-connectors` skill) — `POST /trial-key` with the wallet's
  credential (`wk_` or `near:`) returns a real key string; `GET /wallet/v1/payment-key` reads it
  again, so a wallet derived from a NEAR account stores nothing;
* **redeem a sponsor code** (same skill) — `POST /wallet/v1/sponsorship {code}` puts the sponsor's
  subscription on that same nonce-0 key;
* **create and fund one** — Option A or B above, then hand the string to the
  agent.

Store the string of a key you bought: losing it means creating another. The
nonce-0 key is the one exception — it is derived, and read again on request by
the credential that claimed it.

**If a credential leaks.** No endpoint returns a payment key you bought, so a
leaked `wk_` cannot fetch one. The nonce-0 key is read only by the credential
that claimed it: if that `wk_` leaks, revoking it ends the nonce-0 key too
(another `wk_` of the wallet could never read it). A payment key string that
leaked is itself the secret: close that key (`outlayer keys close <nonce>`; a day
later `outlayer keys claim <nonce>` returns its unspent on-chain deposits and deletes
it — `keys delete` forfeits them) and create another. Do not close or delete a key
while a NEAR top-up of it is in progress: the swapped USDC is delivered by the swap
account and would go back there, not to you. When in doubt, create a new agent.
