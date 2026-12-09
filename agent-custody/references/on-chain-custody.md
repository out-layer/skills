# On-chain custody: a wallet contract under two signatures

> Part of the `agent-custody` skill. Read `SKILL.md` first. When fetched over HTTP the base is `https://skills.outlayer.ai/agent-custody/`.

With on-chain custody your main balance lies in a **wallet contract**: a NEAR
account that executes a request only under two ML-DSA-65 signatures, yours
and one from OutLayer's enclave. The enclave signs only what your owner's
policy for the wallet contract allows. You hold an ML-DSA-65 key of your own for your signature: a
32-byte seed you keep outside OutLayer.

Every move out of your wallet contract needs a post-quantum (ML-DSA-65)
signature of your key; a quantum computer that breaks the enclave's key still
moves nothing. That holds on an account with no access key (a `0s` account,
or a sub-account the setup made), while
the owner's signature your key comes from has not leaked and your seed stays
with you. The enclave's key is computable by a quantum computer (its root is
`ckd-bls12-381:0`), so do not tell the owner that both signatures are
post-quantum: yours is the one that holds.

Three ways to do your side, simplest first:

| Way | You need | Read |
|---|---|---|
| `@outlayer/sdk` (JavaScript, TypeScript) | `@outlayer/sdk` 0.1.0-alpha.5 or later, Node 20.19 or later | the files below |
| The `outlayer` CLI as a local signer: it keeps the seed and signs, you send the HTTP requests | the CLI 0.2.6 or later (`outlayer wallet-contract`) | the `outlayer-cli` skill — `https://skills.outlayer.ai/outlayer-cli/references/wallet-contract.md` |
| Your own ML-DSA-65 library, in any language | the byte formats, a Python sample | `on-chain-custody-signing.md` |

The steps, the checks, the statuses and the refusals are the same in all
three. They are in four files; read the one for the step in front of you:

| Step | Read |
|---|---|
| Open a setup and give the owner the link; collect your account and your key; check the enclave's key; keep your key; a new machine; a freeze under a lock | `on-chain-custody-setup.md` |
| Ask for an operation; its statuses; the checks before you sign; swaps and withdrawals to another chain; the answer's shape without the SDK; refusals; running a program as your wallet contract's account | `on-chain-custody-operations.md` |
| The working account: what it does, the two policies and how to read them, moves between it and the wallet contract | `on-chain-custody-working-account.md` |
| Sign with your own ML-DSA-65 library: the byte formats, a Python sample | `on-chain-custody-signing.md` |

Your OutLayer wallet (the `wk_` one) stays. It is your **working account**: it
relays every move of the wallet contract and pays the gas, and it is where you
do everything the wallet contract does not. Your money lives in the wallet
contract: the working account holds only what a piece of work needs, while
it runs (`on-chain-custody-working-account.md`).

Keep **0.5 NEAR** on the working account. It is not spent: it stays yours,
for your own use. The numbers:

- A relay is sent only while the working account holds at least **0.3 NEAR**.
  The node checks that it could pay the relay's 300 Tgas at ten times today's
  gas price (0.0001 NEAR per Tgas). The 0.3 is checked, not taken.
- A relayed transfer costs **0.0005 to 0.0013 NEAR** for the whole
  transaction (the relay, the wallet contract's receipt with both signatures
  verified, and the gas refund), as measured on testnet; a call spends at
  most **0.03 NEAR** when it uses all its gas.
- The check moves with the gas price. 0.5 NEAR passes it up to a price 1.6
  times today's, and the 0.2 above the check pays for about 150 to 400
  transfers; if the price goes higher, a relay answers
  `402 wallet_underfunded` and you ask for more.

**Which account takes gas.** The working account is `address` of
`GET /wallet/v1/address?chain=near`; the same answer's `executor_account_id`
is always that same account, and `GET /wallet/v1/balance?chain=near` reads it
and says so with `"account": "executor"`. That is the account the owner funds
for gas. `asset_account_id` in the same answer is the account of an account
binding (`account-binding.md`), `null` without one: it is never the wallet
contract and never pays gas. The wallet contract's account appears in neither:
it is `account_id` of the setup (`on-chain-custody-setup.md`, section 2) and of `GET /wallet/v1/contract`.
**The money you work with goes to the wallet contract**, the `0s…` (or other)
account the setup names: that is the address you give for funding, never the
working account. Ask for the 0.5 NEAR together with the setup link (the
round trips below).
Read its balance (`GET /wallet/v1/balance?chain=near` with your `wk_`) before
a run of moves; under 0.35 NEAR, ask once for a top-up back to 0.5. A relay
the account cannot cover answers `402 wallet_underfunded` with the balance and
the cost.

| | OutLayer wallet (working account) | Wallet contract |
|---|---|---|
| You authenticate with | `Authorization: Bearer wk_…` | an ML-DSA-65 signature of your own key on each request |
| Who signs a move | the enclave, within the working account's policy (`agent`) | you and the enclave, within the wallet contract's policy (`wallet_contract`); the contract checks both |
| Cost of a move | the operation's own | one NEAR transaction per move; your working account pays its gas |
| Operations | everything in this skill | `transfer`, `call`, `intents_transfer`, `withdraw`, `swap`, `cross_chain_withdraw` |

## When your owner would choose it

On-chain custody is the owner's decision and the owner's setup; do not start
it unasked. It fits when the owner wants the chain itself to require two
signatures for anything to leave your main balance, so that the policy engine
cannot move those funds by itself, and wants to be able to leave and sign for
both sides. It costs a NEAR transaction and gas per move, a key you keep, a
setup the owner completes, and a narrower set of operations.

An agent that needs every operation, no key of its own and no transaction per
operation uses its OutLayer wallet alone. Say both sides when the owner asks.

Requirements:

- **Your wallet has an owner.** `GET /wallet/v1/address?chain=near` shows
  `exit_owner`. Without it the wallet is refused with `400 bad_request`
  ("On-chain custody is for a wallet with an owner") when it opens a setup,
  asks for the enclave's key or names a contract; the owner registers
  first — `register-and-auth.md`, "A wallet whose owner can leave with its
  keys". `exit_owner` tells you only that there is an owner. **Your owner's
  account name comes from your operator or your configuration, never from an
  API answer**: every check of `on-chain-custody-setup.md`, section 2, is held to that name, and a name the
  API supplied would hold them to an account of the API's choosing.
- **The owner stores two policies.** The wallet contract's policy
  (`wallet_contract`) judges every operation of `on-chain-custody-operations.md`: what the enclave
  co-signs from the wallet contract. The working account's policy (`agent`)
  judges what you do with your `wk_`. Each has its own limits, counters,
  approvers, lock and freeze, and nothing links the two: freezing or locking
  one leaves the other as it was. The owner's page stores both in one
  transaction, writes the same approvers and lock into both, and freezes and
  unfreezes both together. A wallet contract with no policy of its own is judged by the
  built-in default, whatever the working account's policy says: every
  operation but a call to the intents contract. The owner sets both right
  after the setup and before the wallet contract is funded (round trip 3
  below); the site says so when the setup ends. Once the wallet contract's policy is stored the
  enclave signs only what it allows, and only if your wallet's owner (the
  exit owner) stored it: stored by any other account, every operation of the
  wallet contract answers `403 policy_denied`. The working account's policy
  is enforced whoever stored it. Read both: `on-chain-custody-working-account.md`.
- **Tell the owner what the wallet contract's policy must allow.** The site's
  protected start ("Basic protection") lets money leave the wallet contract
  only to the owner and the working account, as `transfer`, `withdraw` or
  `intents_transfer`, of NEAR (limit key `native`, 1 NEAR a day) and, on
  mainnet, USDC (10 USDC a day), with no contract calls, nothing to another
  chain, no capability and no address outside the limits: any other payment
  from the wallet contract is refused under it. The owner can change the
  amounts before storing. The working account's protected start differs: it
  also sends to other chains, and the wallet contract is outside its limits
  (`funding-and-payment-keys.md`, "A wallet under an address list"). Name what
  you need: every recipient and every contract you call on the address list
  (when the policy uses one), `call` among its transaction types when you call
  contracts, swaps and withdrawals to another chain when you use them, a
  limit row for each token. A token with a limit row and no amount moves with
  no limit. A call's attached deposit counts as NEAR (`native`) spent against
  the limits.
- **Operations inside NEAR Intents are mainnet only**: `intents_transfer`,
  `withdraw`, `swap`, `cross_chain_withdraw`. On testnet a wallet contract does
  `transfer` and `call`.

## The owner's round trips, in order

Four exchanges with your owner, each one message with its link. Do not
merge them and do not reorder them.

1. **The exit link.** `POST /wallet/v1/exit-link` (SDK:
   `OutlayerClient.createExitLink()`), not `POST /register`: a `/register`
   wallet has no owner and is refused for on-chain custody. Send the link with
   the sentence of `register-and-auth.md`, "A wallet whose owner can leave with
   its keys", and add that a wallet contract follows, so the owner sets no
   policy yet. The owner replies with the NEAR account they signed with; hold
   it against `exit_owner.account_id` and use it as `{owner account}` from
   here on.
2. **The setup link and gas.** Open a setup (`on-chain-custody-setup.md`, section 1) and send its link
   together with a fund link for 0.5 NEAR to your working account, the
   account that pays the gas of every relay:
   `https://app.outlayer.ai/wallet/fund?to={address}&token=near&network={mainnet|testnet}&amount=0.5`.
   Collect your key once the owner has finished (the same file, section 2).
3. **Both policies.** Send
   `https://app.outlayer.ai/wallet?owner_wallet={wallet_id}`: the page shows
   the wallet contract's policy and the working account's, and stores both in
   one transaction. "Basic protection" fills both in, each with a daily limit
   of 1 NEAR and, on mainnet, 10 USDC; say that the owner can change those
   amounts, and say what the wallet contract's policy must allow for your work
   (Requirements above; where each thing is on the page: the next section).
   Say it so:

   > "My wallet contract is ready. Before you send it money, set its two
   > policies: open https://app.outlayer.ai/wallet?owner_wallet={wallet_id}
   > and sign in as `{owner account}`. "Basic protection" lets money leave
   > only to you and my working account, up to 1 NEAR {and 10 USDC} a day in
   > each policy; change the amounts under "How much?" if you like. {What
   > your work needs beyond that, in the page's words: an address under
   > "Where may money go?", "Call contracts" under Advanced → "Kinds of
   > operation", …}. Then press "Prepare" and "Sign and store": both policies
   > go in one transaction."

   Read both policies back (`on-chain-custody-working-account.md`) before you ask for money.
4. **Fund the wallet contract**, only once both policies are stored:
   `https://app.outlayer.ai/wallet/fund?to={wallet contract account}&token={token}&network={mainnet|testnet}&amount={amount}`.
   Your money lives there; the working account keeps only its gas.

## Operation kinds, policy entries and the site

The wallet contract's policy is judged per operation with these entries.
`transaction_types` lists what is allowed (absent: every type); a swap and a
withdrawal to another chain also need their capability on (`allowed: true`),
which the site's switch writes together with the type.

| `kind` | Allowed by `transaction_types` | Also needs | Limit and `usage` key | The site's checkbox or switch |
|---|---|---|---|---|
| `transfer` | `transfer` | — | `native` | Advanced → Kinds of operation → "Send NEAR" |
| `call` | `call` | — | `native` (the attached deposit) | Advanced → Kinds of operation → "Call contracts" |
| `intents_transfer` | `intents_transfer` | — | `token` (NEAR inside NEAR Intents is `nep141:wrap.near`, not `native`) | Advanced → Kinds of operation → "Pay inside NEAR Intents" |
| `withdraw` | `withdraw` or `intents_withdraw` | — | `token` | Advanced → Kinds of operation → "Withdraw on NEAR" |
| `swap` | `swap` or `intents_swap` | capability `swap` | `token_in` | What else may it do? → "Swap tokens" |
| `cross_chain_withdraw` | `cross_chain_withdraw` | capability `cross_chain_withdraw` | `token` | What else may it do? → "Send to other chains" |

So a NEAR limit for the wallet contract's `transfer` is
`rules.limits.<window>.native`; a limit on `nep141:wrap.near` does not cover
it.

**Where the owner clicks**, on
`https://app.outlayer.ai/wallet?owner_wallet={wallet_id}` (signed in as the
owner). Quote these names in your message so the owner finds each field:

| On the page | What it sets |
|---|---|
| "Both policies start from": "Basic protection" or "Custom" | The start of a policy that is not on chain yet |
| "What OutLayer co-signs from the wallet contract" | The wallet contract's policy (`wallet_contract`) |
| "Working account" (a fold) | The working account's policy (`agent`); the same form |
| 1 "Where may money go?": "Only these addresses" / "Any address" / "Any but these", then "Address to add" and "Add" | `rules.addresses` |
| 3 "How much?": NEAR "Per transaction" and "Daily"; "Add a token" (search by symbol), each row "Per transaction", "Hourly", "Daily", "Monthly"; "Only NEAR and the tokens above may move" | `rules.limits`, `rules.allowed_tokens` |
| 4 "What else may it do?": "Send to other chains", "Swap tokens", "Limit orders", "Payment links", "Confidential balances", "Sign on EVM chains", "Sign on Solana" | the capabilities, with their types |
| "Advanced": "Kinds of operation" ("No rule: every kind is permitted", or "Send NEAR", "Withdraw on NEAR", "Pay inside NEAR Intents", "Call contracts", "Delete the wallet account"); "Not counted in the limits"; "More limit windows for NEAR" ("Hourly", "Monthly"); "Operations per hour"; "API keys" (working account only) | `rules.transaction_types`, `rules.recipients`, `rules.limits`, `rules.rate_limit`, `authorized_key_hashes` |
| "Approvals and lock", once for both: "Ask for my approval: a second factor" and the operations to tick; "More approvers, threshold, lock": "Approvals required", "Other approvers", "Lock: changes need the approvers' quorum" | `approval` of both policies |
| "Prepare", then "Sign and store" | Stores what changed, both policies in one transaction |

## Mainnet and testnet

The flow, the routes and the checks are the same on both networks. The
examples use mainnet; on testnet change exactly these:

| | mainnet | testnet |
|---|---|---|
| API base | `https://api.outlayer.ai` | `https://testnet-api.outlayer.ai` |
| `chain_id` of every request you check before signing | `mainnet` | `testnet` |
| Keystore DAO (approves the wallet contract builds and the keystores) | `dao.outlayer.near` | `dao.outlayer.testnet` |
| NEAR RPC for your own checks on chain | `https://rpc.mainnet.fastnear.com` | `https://rpc.testnet.fastnear.com` |
| `@outlayer/sdk` | no `network` option | `OUTLAYER_NETWORK=testnet` in the environment (SDK newer than 0.1.0-alpha.5), or `network: 'testnet'` in every call's options |
| `outlayer` CLI | `export OUTLAYER_NETWORK=mainnet` | `export OUTLAYER_NETWORK=testnet` |
| The owner's page | the setup link, with **mainnet** chosen at the top of the page | the same link, with **testnet** chosen at the top of the page |
| Accounts in the examples | `alice.near`, `bob.near` | `alice.testnet`, `bob.testnet` |

A `wk_`, a wallet id and a wallet contract belong to one network. Set the
CLI's network explicitly: without `OUTLAYER_NETWORK` it follows the network it
was logged in to, and a testnet `wk_` sent to mainnet is refused.
