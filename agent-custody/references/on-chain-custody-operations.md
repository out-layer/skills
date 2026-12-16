# On-chain custody: operations

> Part of the `agent-custody` skill. Read `SKILL.md` and `on-chain-custody.md` first. When fetched over HTTP the base is `https://skills.outlayer.ai/agent-custody/`.

## 3. Ask for an operation

Every operation carries an `id` of your own: 1 to 64 letters, digits, `-` and
`_`. **The id is your idempotency key.** Asking again under the same id
continues the same operation; the same id with another content is refused
with `409 conflict`. Make the id before the first request and keep it until
the operation ends.

```ts
import { WalletContract } from '@outlayer/sdk';

const contract = new WalletContract({ account, key, teeKeyHash });
// For testnet add: network: 'testnet'

const op = { kind: 'transfer', to: 'bob.near', amount: '1000000000000000000000000' } as const; // 1 NEAR
const state = await contract.run('pay-1', op);
```

`run` asks, checks the returned request, signs your half and relays. `ask`,
`relay` and `get` are its steps, for when you drive them yourself. The SDK
keeps what it signed in memory only: keep each id, its operation and the hash
you signed on disk yourself (see "After a restart" below).

`message`, the request you check and sign, for a transfer and for a call:

```json
{"chain_id": "mainnet", "signer_id": "0s…", "nonce": 0, "created_at_ns": "1800000000123456789",
 "promise": {"receiver_id": "bob.near", "action": {"action": "transfer", "amount": "1000000000000000000000000"}}}
{"chain_id": "mainnet", "signer_id": "0s…", "nonce": 1, "created_at_ns": "1800000000123456789",
 "promise": {"receiver_id": "app.near", "action": {"action": "function_call", "function_name": "do_it",
             "args": "eyJ4IjoxfQ==", "deposit": "1", "gas": "30000000000000"}}}
```

`promise.action` is one object. Every kind of a wallet contract is one of
these two actions: a transfer, or a function call (the NEAR Intents kinds
are calls to `intents.near`).

After it ran, the wallet contract's receipt logs an `EVENT_JSON` with
`"standard": "wallet"`, `"event": "signed_request"` and the request's hash in
base58: the same hash you signed, a check that the chain executed exactly
your request.

Amounts are strings in the smallest unit (yoctoNEAR for NEAR, 24 decimals; the
token's own for a token). A token is its id inside NEAR Intents,
`nep141:<account>`. This list is exhaustive:

| `kind` | Fields | What it does |
|---|---|---|
| `transfer` | `to`, `amount` | Sends NEAR from the wallet contract |
| `call` | `to`, `method`, `args_base64`, `gas`, `deposit` | A function call from the wallet contract; `gas` at most `250000000000000` |
| `intents_transfer` | `to`, `amount`, `token` | A token to another account's balance inside NEAR Intents |
| `withdraw` | `to`, `amount`, `token` | A NEP-141 token out of NEAR Intents to the NEAR account `to` |
| `swap` | `token_in`, `amount_in`, `token_out`, `min_out` | A swap through 1Click; the output arrives in the wallet contract's balance inside NEAR Intents |
| `cross_chain_withdraw` | `to`, `amount`, `token`, `chain` | A withdrawal to the address `to` on another chain through 1Click |

A `call` to a NEAR Intents contract, to the keystore DAO contract or to the
OutLayer contract, a call of a method whose name starts with `w_execute_`, and
a call of a vault's parent-only method (`unilateral_initiate_recovery`,
`finalize_recovery`, `unlocked_add_key`, `set_exit_window`) on any account
are refused: use the
kinds above for NEAR Intents.

### Statuses, and what to do in each

This set is exhaustive.

| `status` | Meaning | Do |
|---|---|---|
| `pending_approval` | The wallet contract's policy asks for its approvers; `approval_id` names the vote, bound to that policy's key | Tell the owner what waits and why, with `https://app.outlayer.ai/wallet/approvals/{approval_id}`. **An approval starts nothing**: after they voted, ask again under the same id with the same operation |
| `awaiting_signature` | Prepared: `message` is the wallet contract's request and `tee_half` the enclave's half over it, `{"public_key", "signature"}` in base64. Usage is counted | Check that `message` is your operation (below), sign your half, relay. `run` does it |
| `relayed` | The transaction `tx_hash` was sent; its outcome is not recorded | Read the operation with `get(id)`; the read settles it |
| `success` | The request executed on chain. For `swap` and `cross_chain_withdraw` it says the input reached 1Click; read again for `route_status` | Done |
| `failed` | The chain refused; `result` carries its failure | Read the failure. The same thing again is a new operation under a new id, taken once the request's time has ended (`409 operation_waiting`, §7) |
| `closed` | Ended with nothing sent, for `reason`: the vote was rejected or expired, an approval was not used within its 24 hours, a prepared request was not relayed within its ten minutes, its transaction was not on chain fifteen minutes after the request was made, the node refused it three times, or it was refused when it was prepared after its approval | Read `reason`. Start a new operation under a new id; after a close that came once `tee_half` was handed out, that is once the request's time has ended (`409 operation_waiting`, §7) |

- The vote lives 24 hours, and an approval is good within them only: ask
  again under the same id before they end, or the operation is closed. Do not
  poll the operation in a tight loop while it waits: asking again is how you
  learn the vote ended.
- **Relay within nine minutes of the answer.** The wallet contract takes a
  request for ten minutes from its `created_at_ns`, which the enclave sets 60
  seconds back. One not relayed in that time is `closed`, and what it counted
  stays counted.
- Nothing is retried on your behalf. A failed or closed operation is over,
  but one that was handed `tee_half` holds the wallet until its request's time
  ends: ten minutes from its `created_at_ns`, and 30 seconds more for the
  chain's clock. Until then a new id is refused with `409 operation_waiting`.
- **After a relay whose outcome you did not get, read the same id.** An error
  or a lost answer does not say the request was not sent: `GET` the operation
  under its id and follow its status. Do not ask for the same payment under a
  new id until the request's ten minutes have passed: an API that kept your
  half back could send both.
- **After a restart, read what is under way**: `GET /wallet/contract/v1/operations` (signed like the rest, empty body; SDK: `contract.list()`) lists your operations that are not over. Continue each by its status. The SDK keeps what it signed under each id in memory only, and `relay(state, op)` needs the operation you asked for: keep each id, its operation and the hash of the request you signed on disk yourself, and never sign a second request under an id after a restart.
- The owner's webhook, when the wallet contract's policy names one, receives `operation_updated` on each change of status.

### Why you sign last, and what you check

The enclave returns a request it built and its half over that request. With
your half added, the wallet contract executes it. Your half must therefore
exist only for a request that is the operation you asked for. **Never sign a
`message` you have not checked.** A refused or waiting operation has no half
of yours anywhere, and that is the property.

`WalletContract.run` and `relay` do the check (`messageIsFor`, and for a route
through 1Click `checkRoute`, below) and throw a `CustodyError` without signing
when it fails. They verify the enclave's half
against `teeKeyHash` (required in the options; from the setup) and sign one
request under an id. The CLI's `wallet-contract sign` does the same checks
for `transfer`, `call`, `intents_transfer` and `withdraw`. Driving it
yourself, do all of this before you sign:

- **Verify the enclave's half.** `tee_half.public_key` hashes to the
  `tee_key_hash` you stored, and `tee_half.signature` is that key's ML-DSA-65
  signature over `NEAR_WALLET_TWO_KEY_ML_DSA_65/V1/TEE` followed by the hash
  of `message`, which you compute yourself.
- **Sign what you can read.** You sign the hash you computed from `message`.
  No field of an answer is a hash to sign: never sign bytes the API hands you.
- **Check `message` is your operation**, every row that applies:

| Kind | `message` must be |
|---|---|
| every kind | `chain_id` is your network (`mainnet` or `testnet`); `signer_id` is your wallet contract's account, and `promise.receiver_id` is not; `created_at_ns` is not ahead of your clock and less than 600 seconds behind it |
| `intents_transfer`, `swap`, `cross_chain_withdraw` | `gas` is `30000000000000` |
| `withdraw` | `gas` is `80000000000000` |
| `transfer` | `receiver_id` is `to`; the action is `transfer` with your `amount` |
| `call` | `receiver_id` is `to`; `function_name`, `deposit`, `gas` are yours; `args` are your `args_base64` |
| `intents_transfer` | `receiver_id` is `intents.near`; `function_name` is `mt_transfer`, `deposit` is `1`; the JSON in `args` is exactly `receiver_id` = `to`, `token_id` = `token`, `amount` = `amount` |
| `withdraw` | `receiver_id` is `intents.near`; `function_name` is `ft_withdraw`, `deposit` is `1`; the JSON in `args` is exactly `token` = your token without `nep141:`, `receiver_id` = `to`, `amount` = `amount` |
| `swap`, `cross_chain_withdraw` | `receiver_id` is `intents.near`; `function_name` is `mt_transfer`, `deposit` is `1`; the JSON in `args` has exactly `receiver_id`, `token_id`, `amount`, with your input token and amount, and a `receiver_id` that is not your account. That address is 1Click's deposit address: check it with 1Click (below) |

**A swap and a withdrawal to another chain: ask 1Click what the address is
for.** The API chose the deposit address, so read
`GET https://1click.chaindefuser.com/v0/status?depositAddress=<receiver_id in args>`
yourself (no key needed) and sign only when every row holds (`checkRoute`
checks exactly these):

| Field | Must be |
|---|---|
| `status` | `PENDING_DEPOSIT`, and `quoteResponse.quoteRequest.deadline` still in the future |
| `quoteRequest.deadline` | no further than 24 hours ahead: it is what the requester asked for, and the API asks for 600 seconds. `quote.deadline`, 1Click's own, is days ahead on every quote and is not checked |
| `quote.depositAddress` | the address in `args` |
| `quoteRequest.swapType`, `depositType` | `EXACT_INPUT`, `INTENTS` |
| `quoteRequest.depositMode` | `SIMPLE`, `null` or absent |
| `quoteRequest.amount`, `originAsset` | your `amount_in` and `token_in` (a withdrawal: `amount`, `token`) |
| `quote.amountIn` | the same amount: the request sends exactly it |
| `quoteRequest.refundTo`, `refundType` | your wallet contract's account, `INTENTS` |
| `quoteRequest.slippageTolerance` | a number, at most `100` (basis points: what the API asks for) |
| `quoteRequest.appFees`, `rebates` | empty, `null` or absent |
| `quoteRequest.customRecipientMsg`, `virtualChainRecipient`, `virtualChainRefundRecipient` | `null` or absent |
| `quoteRequest.referral` | `null`, absent or empty |
| `quoteRequest.confidentiality` | `public`, `null` or absent |
| swap: `destinationAsset`, `recipient`, `recipientType` | `token_out`, your wallet contract's account, `INTENTS`; and `quote.minAmountOut` ≥ `min_out` |
| withdrawal: `recipient`, `recipientType` | `to`, `DESTINATION_CHAIN`; and `destinationAsset` is, in `GET https://1click.chaindefuser.com/v0/tokens`, an entry of the same `symbol` as `originAsset`'s entry, with `blockchain` = your `chain` as 1Click names it (`eth` for `ethereum`) |

1Click unreachable, or any row different: do not sign. Check before the first
signature of a request; relaying the same signed request again (its answer
was lost) needs no second check: by then the address may have its deposit.

If a check fails, do not sign, do not relay, and tell the owner: the API
returned a request you did not ask for.

## 4. Swaps and withdrawals to another chain

- The state carries `quote`: `amount_in`, `amount_out`, `min_amount_out`,
  `deadline`, `time_estimate`. A swap whose quote guarantees less than your
  `min_out` is refused with `400 below_min_amount_out` and nothing is counted.
- **The result of a swap returns to the wallet contract**: the output arrives
  in its balance inside NEAR Intents, and so does a refund.
- The quote waits ten minutes for your input. Relay at once; an input that
  arrives later is returned by 1Click to the wallet contract.
- `success` means the input reached 1Click's deposit address. Read the
  operation again: `route_status` is 1Click's own status of the route.

## 6. Without the SDK

| You have | Do |
|---|---|
| The `outlayer` CLI | `outlayer wallet-contract setup`, `sign-request` and `sign` keep your seed and make every signature; you send the HTTP requests. The `outlayer-cli` skill: `https://skills.outlayer.ai/outlayer-cli/references/wallet-contract.md` |
| An ML-DSA-65 library | Read `on-chain-custody-signing.md`: the headers, the signed bytes, the request's hash, your half, and a Python sample checked against the test vectors |

Sizes to allow for: `x-agent-signature` is 4412 characters, so a proxy or an
HTTP client that limits one header has to let it through; the relay's body is
about 7 KB.

The answer of all three operation routes has the same shape: `id`, `status`,
`request_hash` always; `approval_id` while `pending_approval`; `message` and
`tee_half` while `awaiting_signature`; `tx_hash` from `relayed` on; `result`
on `failed`, and on `success` when the call returned a JSON value; `reason` on `closed`; `quote` and `route_status`
for a route through 1Click. `request_hash` is the hash of your operation, what
approvers sign; it is not the hash of `message`, and it is not what you sign.
Two operations of the same content have the same `request_hash`: a vote names
its `approval_id` as well, so it counts for that approval alone, once.

## 7. Refusals

A refusal of `POST …/operations` creates no operation under the id. With the
SDK a refusal is a `CustodyError` with `code` and `status`; one with neither
is the client's own check. Nothing was signed then, with one exception that
says so in its text: a relay whose answer names another id, after the half was
sent. Read the operation with `get`.

| HTTP | `error` | Retry? | Do |
|---|---|---|---|
| 400 | `bad_request` | no | Fix the request: a header (`x-agent-signature` is base64 with padding, 4412 characters), the body (`agent_half` is an object of two base64 strings), the `id`, or a kind a wallet contract does not do (use the working account). Also: the wallet has no owner |
| 400 | `below_min_amount_out` | later, or with a lower `min_out` | The quote guarantees less than `min_out`; the body carries `min_amount_out` and `quoted_min_amount_out`. Nothing was counted |
| 400 | `upstream_rejected`, `no_liquidity`, `unsupported_token`, `unsupported_chain` | no | What 1Click answered to the quote. Change the route |
| 401 | `invalid_signature` | after fixing | The request is not signed by the key whose hash is in your wallet contract's pair, the timestamp is outside 120 s, or the account is no wallet's wallet contract. On `relay`: `agent_half` is not your key's signature over this operation's request. Check the clock, the account, the signed bytes |
| 403 | `policy_denied` | no | The wallet contract's policy refuses it, or that policy was stored by an account that is not its owner; `message` says why. Tell the owner; do not split the operation or send it another way |
| 403 | `wallet_frozen` | no | The wallet contract's policy is frozen: by the owner, or by the policy itself. Under a lock either freeze is lifted only with that policy's approvers' quorum (a policy write with `unfreeze` and `policy_of: wallet_contract`). A freeze of the working account's policy alone does not stop this route. Tell the owner |
| 403 | `wallet_contract_refused` | no | The enclave does not serve the account as your wallet contract: its build is not an approved one, it has an extension, signatures are switched off, or its pair is not this wallet's; `message` says which. Tell the owner |
| 404 | `request_not_found` | no | No operation under this id (`GET`, `relay`), or no setup was opened (`GET /wallet/v1/contract/setup`) |
| 409 | `conflict` (setup) | no | `GET /wallet/v1/contract/setup`: the sealed key waited 24 hours and was not collected. Open a new setup and give the owner the new link |
| 409 | `conflict` | yes | The nonce was taken: sign again with a new nonce. Or the `id` was used for another content: take a new id |
| 409 | `wallet_busy` | yes, later | Another operation is using this wallet, one of the working account included: one runs at a time, across both policies |
| 409 | `conflict` (votes) | later | 20 operations already wait for the approvers. When a vote has ended, ask for that operation again or list your operations: that closes it and frees its place |
| 402 | `wallet_underfunded` | after funding | `relay`: the working account cannot pay the relaying transaction. The operation still waits for your half, and the refused send counts as one of its three: fund the account first, then relay again |
| 422 | `tx_rejected_by_node` | yes | `relay`: the node did not take the transaction. Relay again |
| 503 | `chain_unavailable` | yes, later | `relay`: the node could not be reached, or it answered that the transaction expired. Nothing was sent; read the operation, then relay again while its ten minutes last |
| 503 | `keystore_error` | yes, later | The enclave could not be reached or answered with an error. Nothing was signed; ask again under the same id |
| 409 | `conflict` (collected) | no | `POST /wallet/v1/contract/setup/collected`: the wallet has no finished setup to collect |
| 409 | `operation_waiting` | later | Another operation of this wallet was handed `tee_half`, did not succeed, and is within its ten minutes from `created_at_ns` and 30 seconds more: a wallet has one prepared request at a time. `waiting_operation_id` names it (SDK: `waitingOperationId`). Read it by that id, relay it if it is still wanted, or ask again once its time has ended; there is no cancel. Your own id continues |
| 503 | `upstream_unavailable` | yes, later | A swap or a withdrawal to another chain whose quote could not be counted against the wallet's budget: nothing was prepared |
| 400 | `insufficient_balance` | after funding | A swap or a withdrawal to another chain sends more than the wallet contract holds inside NEAR Intents |
| 429 | `rate_limited` | later | Too many quotes for this wallet |
| 429 | `operation_limit_reached` | after `Retry-After` | The wallet's counted ceiling on operations is reached |

**A relay is sent at most three times.** Every send the node did not take
(`402`, `422`, `503 chain_unavailable` from the node) counts, and the fourth
`relay` closes the operation without sending; what it counted stays counted.

## 8. Running a program as your wallet contract's account

By default a program you call runs under your wallet's own name: the guest
sees `NEAR_SENDER_ID` = your wallet's NEAR account. Ask for the wallet
contract's account per call:

```bash
curl -s -X POST -H "Content-Type: application/json" \
  -H "X-Payment-Key: $PAYMENT_KEY" \
  -d '{"input":{"operation":"status"}, "use_bound_identity": true}' \
  "https://api.outlayer.ai/call/<owner>/<project>"
```

- The name is the wallet contract's only when your wallet has no active
  account binding: an active binding's account wins.
- The guest's `NEAR_SENDER_ID` is your wallet contract's account. Billing does
  not follow the name: `NEAR_USER_ACCOUNT_ID` stays the account that paid.
- The wallet is taken from the payment key you sent. Before the program is
  given the name, the enclave confirms from the chain that your wallet is the
  wallet of that wallet contract; a job that fails this is refused, never run
  under your own name instead.
- `request_execution` on chain takes the same flag in `params`
  (`{"use_bound_identity": true}`). There the wallet is matched by the caller
  of the transaction, so send it from your wallet with `POST /wallet/v1/call`.
- `409 no_bound_identity` on `/call`, before anything is priced or charged:
  `terminal: true` — the payment key names no wallet; `terminal: false` — the
  wallet has no wallet contract. Drop the flag, or finish the setup (`on-chain-custody-setup.md`).
- **The flag changes a name.** It gives the program no signature of the wallet
  contract; a move out of it is an operation of section 3.
