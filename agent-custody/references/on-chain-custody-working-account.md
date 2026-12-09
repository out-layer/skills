# On-chain custody: the working account and the two policies

> Part of the `agent-custody` skill. Read `SKILL.md` and `on-chain-custody.md` first. When fetched over HTTP the base is `https://skills.outlayer.ai/agent-custody/`.

## 5. The working account

Your money lives in the wallet contract: give its account to whoever funds
you. Do from your OutLayer wallet, with your `wk_`, everything a wallet
contract does not: a confidential balance (`confidential.md`), a limit order
(`limit-orders.md`), a venue's trading account (the Hyperliquid and Polymarket
connector skills), payment checks, message and transaction signing, buying a
payment key. Asking the wallet contract for one of these answers
`400 bad_request`.

| You need | Do |
|---|---|
| Funds on the working account | An operation of the wallet contract to your wallet's own NEAR `address`: `transfer` for NEAR, `intents_transfer` for a token inside NEAR Intents, `withdraw` for a token on NEAR itself. A token you will return: take it with `intents_transfer` ("Moves between the two", below) |
| A payment key | Its purchase pays from the working account's own NEAR or its USDC on NEAR, not inside NEAR Intents: move exactly the price with `transfer` or `withdraw`, then buy the key (`funding-and-payment-keys.md`, section 5) |
| To return funds | An ordinary operation of the working account to the wallet contract's account: `POST /wallet/v1/transfer` for NEAR, `POST /wallet/v1/intents/transfer` for a token inside NEAR Intents, `POST /wallet/v1/call` with `ft_transfer` for a token on the working account's NEAR account (a call: counted, and only where the working account's policy allows calls; without that the token stays on the working account) |
| Gas | Keep 0.5 NEAR on the working account: it pays for every relay. Under 0.35 NEAR, ask the owner for a top-up back to 0.5 (`funding-and-payment-keys.md`) |

**The wallet contract is your cold wallet, the working account your hot one.**
Take out only what a piece of work needs. When the work is done, or a position
closes, send everything back to the wallet contract: what is left, what the
work earned, what you withdrew from a venue. Between pieces of work the
working account holds only its gas reserve. What lies on the working account
is under the enclave's key within the working account's policy, as for any
OutLayer wallet; what lies in the wallet contract is under two signatures and
the wallet contract's policy.

**Two policies, two sets of limits.** Read both before you plan, with your
`wk_`:

```bash
# The working account's policy (agent): what you do with your wk_
curl -s -H "Authorization: Bearer $API_KEY" https://api.outlayer.ai/wallet/v1/policy
# The wallet contract's policy: what the enclave co-signs from the wallet contract
curl -s -H "Authorization: Bearer $API_KEY" "https://api.outlayer.ai/wallet/v1/policy?of=wallet_contract"
```

Both answers have the same fields:

| Field | Meaning |
|---|---|
| `policy_of` | `agent` (the working account's) or `wallet_contract` |
| `wallet_pubkey` | The key the policy is stored under on the policy contract, `ed25519:<hex>`: the wallet's own key for `agent`, `contract_policy_pubkey` of `GET /wallet/v1/contract` for `wallet_contract` |
| `controller` | The wallet's own key, `ed25519:<hex>`: the same in both answers |
| `policy` | `stored`, or `none`: no policy of its own. The wallet contract's `none` means the built-in default (every operation but a call to the intents contract), not the working account's policy. Absent when the API could not read the chain |
| `frozen` | `true` when either freeze below holds: nothing starts under this policy |
| `policy_frozen` | The policy's own `frozen` member; lifted only by a policy write |
| `contract_frozen` | The owner's `freeze_wallet` on this entry of the policy contract (not the wallet contract); under a lock lifted only by a write with `unfreeze` |
| `version` | The policy's version on chain. Absent when the chain could not be read or there is no policy |
| `locked` | `true`: the next change of this policy needs its approvers' quorum. Absent when the chain could not be read |
| `rules`, `approval`, `capabilities`, `authorized_key_hashes`, `refund_addresses` | The policy as written |
| `usage` | `{"daily": {"<key>": {"spent": "<minimal units>"}}, "hourly": {…}}`, this policy's own counters for the UTC day and the clock hour |

Limits and `usage` are keyed by token: NEAR leaving the wallet contract by
`transfer` (and a call's deposit) is `native`; NEAR inside NEAR Intents is
`nep141:wrap.near`, a key of its own; any other token is its
`nep141:<contract>` id. `usage` is gross: on the working account it includes
the payments to an exempt address (the wallet contract under the protected
start), which the limits do not count, so what is left of a limit is not
readable there; estimate it as `funding-and-payment-keys.md`, "An address
outside the limits", says. `?of=wallet_contract` on a wallet with no wallet
contract answers `400 bad_request`. To hold these answers to the chain
yourself: `verify-your-policy.md`.

| What you do | Judged and counted by |
|---|---|
| An operation of the wallet contract (`POST /wallet/contract/v1/operations`, `on-chain-custody-operations.md`), a move to the working account included | the wallet contract's policy |
| Anything with your `wk_` on the working account, a return to the wallet contract included | the working account's policy |

A vote is bound to the key of the policy it is about: approvers of one policy
release nothing under the other. Usage is counted when a request is prepared
(`awaiting_signature`) and is not given back: not when you never relay it, and
not when it fails on chain. Ask only for what you will execute. You never
store a policy: the owner does.

**Moves between the two.** Take out of the wallet contract only what a piece
of work needs: the wallet contract's limits are how much may leave it in a
period, and what you take out is gone from that period's allowance. Return
the rest. The site's protected start of the working account's policy marks
the wallet contract exempt in `rules.recipients` (`funding-and-payment-keys.md`,
"An address outside the limits"); read that policy to see whether it is there:

| Move | Under the site's protected starts |
|---|---|
| Wallet contract → working account | counted in the wallet contract's limits like any payment from it |
| Working account → wallet contract | `transfer` of NEAR or `intents_transfer` of a token: outside the working account's limits, its hourly count and its approvals, whatever was spent that day. Still held to the token list: NEAR and the tokens with a limit row; a token without one cannot be returned until the owner adds a row. A token on the working account's NEAR account goes back only as an `ft_transfer` call (below) |

**How a token goes out decides how it comes back.** Plan the return before
you take a token out:

| Taken out of the wallet contract with | Lands | Goes back with | Under the working account's policy |
|---|---|---|---|
| `intents_transfer` to your working account | its balance inside NEAR Intents | `POST /wallet/v1/intents/transfer` to the wallet contract | outside the limits, where the wallet contract is exempt (the protected start marks it so) |
| `withdraw` to your working account | its NEAR account, on the token's contract | only `POST /wallet/v1/call` with `ft_transfer` on the token's contract | counted in the limits, waits for the approvers where the policy has them (a call never runs on `auto_up_to`), and is refused unless the policy allows calls: the call's receiver is the token's contract, not the wallet contract, so the exemption does not apply. The protected start allows no calls |

Prefer `intents_transfer` for a token you will return. Take a token out with
`withdraw` only when the work needs it on the NEAR account; then ask the owner
to allow the call first, or the token stays on the working account:

> "To return {token} from my working account to the wallet contract I need
> one `ft_transfer` call. Please allow it in my working account's policy on
> https://app.outlayer.ai/wallet/manage (sign in as `{owner account}`, open
> my wallet's policies, the "Working account" fold): Advanced → Kinds of
> operation → Call contracts, with `{token contract}` on the address list
> if the policy uses one. The call counts in that policy's limits."
