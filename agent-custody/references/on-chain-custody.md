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
| `@outlayer/sdk` (JavaScript, TypeScript) | `@outlayer/sdk` 0.1.0-alpha.5 or later, Node 20.19 or later | this file |
| The `outlayer` CLI as a local signer: it keeps the seed and signs, you send the HTTP requests | the CLI 0.2.6 or later (`outlayer wallet-contract`) | the `outlayer-cli` skill — `https://skills.outlayer.ai/outlayer-cli/SKILL.md`, "Wallet contract" |
| Your own ML-DSA-65 library, in any language | the byte formats, a Python sample | `on-chain-custody-signing.md` |

The steps, the checks, the statuses and the refusals below are the same in
all three.

Your OutLayer wallet (the `wk_` one) stays. It is your **working account**: it
relays every move of the wallet contract and pays the gas, and it is where you
do everything the wallet contract does not. Your money lives in the wallet
contract: the working account holds only what a piece of work needs, while
it runs (section 5).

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
it is `account_id` of the setup (section 2) and of `GET /wallet/v1/contract`.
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
  API answer**: every check of section 2 is held to that name, and a name the
  API supplied would hold them to an account of the API's choosing.
- **The owner stores two policies.** The wallet contract's policy
  (`wallet_contract`) judges every operation of this file: what the enclave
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
  is enforced whoever stored it. Read both in section 5.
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
2. **The setup link and gas.** Open a setup (section 1) and send its link
   together with a fund link for 0.5 NEAR to your working account, the
   account that pays the gas of every relay:
   `https://app.outlayer.ai/wallet/fund?to={address}&token=near&network={mainnet|testnet}&amount=0.5`.
   Collect your key once the owner has finished (section 2).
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

   Read both policies back (section 5) before you ask for money.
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

## 1. Open a setup and give the owner the link

With `@outlayer/sdk`:

```ts
import { openSetup, collectSetup, SetupKey } from '@outlayer/sdk';

const options = {
  apiKey: process.env.OUTLAYER_API_KEY!, // your wk_
  // your wallet's owner account, from your operator or your configuration:
  // never from an API answer
  owner: 'alice.near',
  // your wallet id: `wallet_id` of `GET /wallet/v1/address?chain=near`
  // under your wk_ (SDK: `getAddress('near')` on a client made with it;
  // the exit link that made your wallet does not return it);
  // never from an answer about the setup
  walletId,
  // network: 'testnet',
};
const setup = await openSetup(options);
// setup.url       → https://app.outlayer.ai/wallet/custody#to=<hash of your one-time key>&setup=<token>
// setup.expiresAt → the link works for 24 hours
// setup.key       → your one-time key: save it now (below)

// save the one-time key beside your wk_ and your seed: a file of mode 600, outside any repository
const saved = setup.key.exportSecret(); // "outlayer-setup-key-v1:" + 64 lowercase hex
// later, in this process or a new one, until the owner has finished:
//   const collected = await collectSetup({ ...options, store }, SetupKey.importSecret(saved));
// once collectSetup returned and your seed is stored, delete the saved key
```

Save the one-time key right after `openSetup`: it is what opens the owner's
signature your key comes from, so keep it as you keep your seed (never in a
log or a chat), and delete it once you collected. An agent that works in
turns sends the link, ends its turn, and on later turns calls `collectSetup`
with `SetupKey.importSecret(saved)` until it returns the key (`null` means the
owner has not finished; ask again on a later turn). A saved key opens that one
setup only; opening a setup again ends the link you gave and its key. This
needs `@outlayer/sdk` newer than 0.1.0-alpha.5; with alpha.5 keep one process
alive from `openSetup` to `collectSetup`, up to the link's 24 hours.

A testnet agent sets `OUTLAYER_NETWORK=testnet` in its environment (SDK newer
than 0.1.0-alpha.5): every SDK call that passes no `network` then runs on
testnet; an explicit `network` option wins, and any other value of the
variable throws.

With the CLI: `outlayer wallet-contract setup --owner alice.near --wallet-id <your wallet id>` prints the
link, waits for the owner and does step 2 as well.

Without either: make a one-time X-Wing key pair (ML-KEM-768 and X25519; the
Python helper is in `on-chain-custody-signing.md`), keep the secret, and send
the public key: 1216 bytes in standard base64 with padding, 1624 characters.

```bash
curl -s -X POST -H "Authorization: Bearer $API_KEY" -H "Content-Type: application/json" \
  -d '{"recipient_public_key":"<your one-time X-Wing public key, 1624 base64 characters>"}' \
  "https://api.outlayer.ai/wallet/v1/contract/setup"
# → {"token":"<64 hex>","expires_at":"2026-11-27T12:00:00Z"}
# The link is https://app.outlayer.ai/wallet/custody#to=<SHA3-256 of the public key's 1216 bytes, 64 lowercase hex>&setup=<token>
```

**Build the link yourself, with `to`.** `to` is the SHA3-256 of your one-time
public key. The page gets the key from the API and seals to it only when it
hashes to `to`, so the API never chooses whom it seals to. Use the answer's
`token` only when it is exactly 64 lowercase hex characters, and put `to`
first: a token that carried `&to=…` of its own would name another key. The
page refuses a link without `to`, or with `to` or `setup` twice. What it seals
is the owner's signature, not your key: you make your key from it yourself
(step 2).

**Give the link to your owner yourself, where they know it is you.** Whoever
makes a setup link receives the agent's key when the owner signs on it, so an
owner is told to sign only on a link from their own agent. Never pass on a
setup link you did not make, and tell your owner not to sign on one that
reached them some other way.

Tell the owner what the link does, with the link:

> "To keep my main balance in a wallet contract that moves nothing without two
> signatures, mine and one from OutLayer's enclave given only within your
> policy, open this link, choose {mainnet or testnet} at the top of the page
> and connect as `{owner account}`:
> `https://app.outlayer.ai/wallet/custody#to={hash of your one-time key}&setup={token}`
> You will sign one message that becomes my key and send 0.02 NEAR for the
> fees, most of which comes back to you; the page creates my account (by
> default a new one with no key; a sub-account of yours or your own account
> are the other options). The link works for 24 hours. Please also send
> 0.5 NEAR to my working account, which pays the gas of my moves and is not
> where my money goes:
> `https://app.outlayer.ai/wallet/fund?to={working account}&token=near&network={mainnet or testnet}&amount=0.5`
> Do not fund the wallet contract yet: next I will ask you to set its two
> policies."

Round trip 3 (both policies) comes after you collected your key: its link
and what to say are in "The owner's round trips, in order".

Rules:

- **The link is a credential for 24 hours**, and ends when the owner has
  finished. For a wallet with no wallet contract yet, whoever finishes it
  first names it: a new `0s…` account, a sub-account of the owner's, or the
  owner's own account. A wallet that has one moves to another account, or is
  handed over again, only with the owner's own signature of that hand-over,
  which the page asks for.
  Give it to the owner and to nobody else: send it to the owner directly,
  never print it to a log, a shared chat, an issue or a status message, and
  do not keep it after the owner has finished. If the owner says the page told
  them the setup was already finished, and they did not finish it, open a
  new setup at once and use nothing from the one you collected.
- **Opening a setup again ends the earlier link** and discards a key that was
  left and not collected. Open again only when the link expired or was lost.
- The account has no access key in the end, whichever the owner picks
  (except their own account, which keeps their keys): nothing moves without
  both signatures, and the owner alone acts on it only through the exit.

## 2. Collect your account and your key

```ts
const collected = await collectSetup(
  {
    ...options,
    // called once every check has passed: store all three, read them back, return.
    // The API drops its sealed copy as soon as this returns, so nothing is stored after it.
    store: async ({ account, seed, teeKeyHash }) => saveWalletContract({ account, seed, teeKeyHash }),
  },
  setup.key,
);
if (collected === null) {
  // the owner has not finished: ask again later
} else {
  // the wallet contract's account, your AgentKey, its 32-byte seed, the hash of the enclave's key
  const { account, key, teeKeyHash, sealedKeyDropped } = collected;
  // sealedKeyDropped === false → the API still holds the sealed key: call dropSealedKey(options)
}
```

`collectSetup` does every check below and throws when one fails. `walletId`
is required. It tells the API to drop the sealed key only after `store`
returned; without `store` it drops nothing and you call
`dropSealedKey(options)` once your seed is stored.

Without the SDK:

```bash
curl -s -H "Authorization: Bearer $API_KEY" "https://api.outlayer.ai/wallet/v1/contract/setup"
# not finished → {"wallet_id":"…","done":false,"collected":false}
# finished     → {"wallet_id":"…","done":true,"collected":false,"account_id":"agent.alice.near",
#                 "agent_public_key":"<2604 base64 characters>","sealed_agent_key":"<1644 base64 characters>"}
# after you collected → the same without sealed_agent_key, "collected":true
```

Anyone who knows your one-time public key can seal to it, the API included.
So take nothing of this answer on its word; use the key only when all hold
(helpers in `on-chain-custody-signing.md`):

1. `wallet_id` is your wallet id, as you read it from `GET /wallet/v1/address`
   under your `wk_` (section 1);
2. `open_sealed`: `sealed_agent_key` opens with your one-time key for
   `wallet_id`, first byte `4`, 1233 bytes: the owner's 64-byte signature and
   the 32-byte Ed25519 key that made it;
3. `nep413_ok`: the signature is NEP-413 over the message you build yourself
   from your owner and `wallet_id` (recipient `outlayer-agent-key`, the fixed
   nonce, no callback URL);
4. through a NEAR RPC, not the API: `view_access_key` of your owner and
   `ed25519:<base58 of that key>` answers `"permission":"FullAccess"`;
5. `agent_seed`: the seed derived from the signature gives an ML-DSA-65 key
   whose public key is exactly `agent_public_key`;
6. the enclave's key hash passes the check below;
7. `account_id` is one of exactly three, with your owner's name as your
   operator or configuration gave it (not `exit_owner`, not any name in an
   answer):
   - your owner's account itself;
   - an account under it: `account_id` ends with `.` + your owner's account
     (`agent.alice.near`, `a.b.alice.near`);
   - 42 characters, `0s` and 40 lowercase hex, **and** equal to the `0s`
     address you compute yourself from the hash of your public key,
     `tee_key_hash` and the published build's code hash
     (`643492638ab7a0ff336f28dec2e9cfb03070104365f7f6646ffe32d3730a1076`;
     the SDK and the CLI hold a `0s` address to it, and also read the code
     hash of an owner's account or a sub-account on chain and refuse another
     build). On chain, `view_account` of a `0s` account shows the build as
     `global_contract_hash`, in base58
     (`7kAGM1qsPXaU2dL7vaUxwM3K4UhHmsq68HPtpbuUvga9`); its `code_hash` is
     `11111111111111111111111111111111`:
     `0s` + hex of the last 20 bytes of Keccak-256 (the original Keccak, not
     `hashlib.sha3_256`) of the contract's `StateInit`. `zero_s_account` in
     `on-chain-custody-signing.md` computes it; the SDK's
     `deterministicAccount(agentKeyHash, teeKeyHash)` is the same
     computation. Without the SDK or the CLI you accept a `0s` account only
     by computing it this way: if you cannot, do not accept it.

   Refuse any other account, whatever step 8 answers for it: anyone can
   deploy a contract that returns your pair. An account of your owner's is
   your owner's to keep, with whatever else runs there;
8. through the RPC, the view `w_public_key` of `account_id` answers exactly
   the hash of your public key followed by `tee_key_hash` (128 lowercase
   hex). The hash of a key is
   `SHA3-256("near:ml-dsa-65-pubkey-hash:v1" ‖ the key's 1952 bytes)`;
9. store your seed, read it back, and only then tell the API to drop the
   sealed key: `POST /wallet/v1/contract/setup/collected` with your `wk_` and
   no body. Posting again answers the same.

The sealed key waits 24 hours from the moment the owner finished. After that
`GET /wallet/v1/contract/setup` answers `409 conflict`: open a new setup and
give the owner the new link.

If any fails, do not use the key and tell the owner. `404 request_not_found`
means this wallet has opened no setup, or its owner did not finish the one it
opened within the token's 24 hours: open a new one.

`account_id` is your address for your main balance: give it to whoever funds
you. Funds sent to it move only under both signatures.

### Check the enclave's key before you use it

`GET /wallet/v1/contract/key` (with your `wk_`) answers `tee_key_hash` (64
hex), `standard`, `root`, and the keystore's statement of them: `scope`,
`keystore_public_key` (`ed25519:<base58>`), `tee_key_signature` (128 hex). The
API carries the hash and could put its own there, so use `tee_key_hash` only
when all of these hold (`collectSetup` and `verifyTeeKey` do it):

1. `standard` is exactly `wallet-two-key-ml-dsa-65` and `root` is exactly
   `ckd-bls12-381:0`. This list is exhaustive: refuse any other value;
2. `scope` is exactly `owner:<your owner>:<generation>`, the generation a
   decimal number from 1 with no leading zero;
3. `tee_key_signature` is the Ed25519 signature by `keystore_public_key` over
   the UTF-8 text you build yourself, seven lines joined by `\n`, no newline
   at the end: `OUTLAYER_WALLET_CONTRACT_TEE_KEY/V2`, `dao:<DAO>`,
   `scope:<scope>`, `wallet:<wallet_id>`, `standard:<standard>`,
   `root:<root>`, `tee_hash:<tee_key_hash>`. `<DAO>` is `dao.outlayer.near`
   (`dao.outlayer.testnet` on testnet), never a value from the answer;
4. the DAO's view `is_keystore_approved({"public_key":"<keystore_public_key>"})`,
   read through a NEAR RPC, answers `true`.

If any fails, do not use the hash and tell the owner. Store `tee_key_hash`
beside your seed: you verify the enclave's half of every request against it.

### Keep the key

- **The seed is your own secret.** Store it as you store your `wk_`. Never put
  it in chat, in a log or in a request. No API route takes it.
- **Keep it outside OutLayer.** Not in OutLayer secrets, and not where a
  program running as your wallet contract's account can read it: the enclave
  holds the other key, and the two must never meet.
- `collectSetup` returns the key's 32-byte `seed` beside the `AgentKey`. Store
  the seed in your secret storage; `AgentKey.fromSeed(seed)` builds the same
  key after a restart. The seal opens with your one-time key alone, and the
  API drops it once you collected: keep the seed.
- **The owner can derive the key again.** It comes from one signature of the
  owner's own key, and the owner's wallet makes the same signature on request.
  A lost key is not lost funds: tell the owner, and open a setup again. It
  must be the same key of the owner's account that signed at the first setup:
  another key makes another agent key, and the page refuses it with nothing
  sent, naming the key that signed. Ask the owner to sign with another of
  their full-access keys, and to keep that key while you hold funds. Only if
  no key of theirs makes it (or the contract on record is not theirs), the
  page offers a new wallet contract for the key they have; the funds in the
  old contract do not follow, so say that before they choose it.
- If your key may have leaked, tell the owner at once:

  > "My key may have leaked. Freeze both of my policies on
  > https://app.outlayer.ai/wallet/manage (sign in as `{owner account}`) —
  > the wallet contract's freeze is the one that stops moves with my key."

  Each policy has its own freeze: `freeze_wallet` freezes the entry it names,
  and freezing the working account's policy alone leaves the wallet
  contract's running. The site's freeze freezes both in one transaction; an
  owner acting outside the site sends one `freeze_wallet` action per key, the
  working account's and `contract_policy_pubkey`, in one transaction. The
  owner then sets up another agent on another account and moves the assets
  there. Under a lock the owner cannot lift a freeze alone: each policy's
  approvers lift its own freeze with a policy write that carries `unfreeze`
  and that policy's `policy_of`, and the assets move after that. The key of
  one wallet is always the same key.

### On a new machine, without the old files

You have lost your `wk_` and your seed. Walk the owner through it; the funds
stay in the wallet contract the whole time.

1. Make a new key: `wk_` and 64 random lowercase hex characters. Give the owner
   its SHA-256 fingerprint (hex of the hash of the whole string), never the key.
   Until a policy names it, the key answers `401 invalid_api_key` ("Invalid or
   revoked API key"): that is the expected answer while you wait.
2. The owner stores the policy with your fingerprint as the wallet's key
   (`authorized_key_hashes`) and removes the lost key. The keys that run your
   `wk_` are the ones the working account's policy (`agent`) names. On the site:
   `https://app.outlayer.ai/wallet/manage`, sign in as the owner, open the
   wallet's policies, open the "Working account" fold, then "Advanced" →
   "API keys" → "Add a key" → "I have only its fingerprint", then "Remove"
   on the lost key, then "Prepare" and "Sign and store". Without the
   site, the owner does it through the API with their own signature (below).
   A locked policy needs its approvers. Say it so:

   > "I lost my machine; the funds stay in the wallet contract. Open
   > https://app.outlayer.ai/wallet/manage, sign in as `{owner account}`, open
   > my wallet's policies, and in my working account's policy add my new key
   > by its fingerprint `{fingerprint}` (Working account → Advanced → API
   > keys → Add a key → I have only its fingerprint), remove the old key from
   > the list, then Prepare and Sign and store."

   **The list is the whole list**: a key the policy does not name stops
   working when the policy is stored. Read `authorized_key_hashes` of
   `GET /wallet/v1/policy` after the owner stored it: if the lost key's
   fingerprint is still there, the lost machine still runs the working
   account — ask the owner to remove it.
3. Wait until `GET /wallet/v1/address?chain=near` answers to your new key (a
   few seconds). Open a setup with it and give the owner the link. The owner
   signs with the key used at the first setup, then signs once more on the
   page to give you the key of that wallet contract: a wallet that has one is
   set up again only with the owner's word, never with your `wk_` alone. You
   collect the same agent key (section 2), for the same account. Say it so:

   > "Open this link, choose {mainnet or testnet} at the top of the page and
   > connect as `{owner account}`: {link}. Sign the message with the same key
   > of your account you used the first time — another key makes another
   > agent key — then sign once more to give me the key of the wallet
   > contract I already have. Nothing moves."

   Until the new setup is opened, `GET /wallet/v1/contract/setup` still
   answers the previous one, its account and agent key included: take the
   account only from the collect (section 2), never from that answer.
4. A wallet created from a link with a named seed (`{"seed": "…"}` in
   `POST /wallet/v1/exit-link`) is found by that seed again: keep it where
   you keep your configuration, not only on the machine.

#### The owner's part through the API

The owner runs this on their own machine, with their own full-access key.
**Never ask for the owner's key or token, and never run this yourself**: the
owner's key is what stores the policy you are held to. You write the commands;
the owner runs them. They rewrite the working account's policy (`agent`, the
default of `policy_of`), stored under the working account's key, and leave the
wallet contract's as it is.

The owner's credential is `Bearer near:<token>`: base64url of
`{"account_id","seed","pubkey","timestamp","signature","master":"owner"}`, the
signature an ed25519 signature of the plain text `auth:<seed>:<timestamp>:@owner`
by a full-access key of the owner (not NEP-413: a browser wallet cannot make
it; near-cli's key file can). A token is good for 30 seconds, so make one per
request. `owner-token.mjs`, with no dependencies:

```js
import { createPrivateKey, sign } from 'node:crypto';
import { readFileSync } from 'node:fs';
const [account, seed] = process.argv.slice(2);
const B = '123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz';
const unb58 = (t) => { let n = 0n; for (const c of t) n = n * 58n + BigInt(B.indexOf(c));
  let h = n.toString(16); if (h.length % 2) h = '0' + h;
  return Buffer.concat([Buffer.alloc(t.match(/^1*/)[0].length), Buffer.from(n ? h : '', 'hex')]); };
const b58 = (b) => { let n = BigInt('0x' + (Buffer.from(b).toString('hex') || '0')), o = '';
  while (n > 0n) { o = B[Number(n % 58n)] + o; n /= 58n; } for (const x of b) { if (x) break; o = '1' + o; } return o; };
const { public_key, private_key } = JSON.parse(readFileSync(process.env.OWNER_KEY_FILE, 'utf8'));
const key = createPrivateKey({ format: 'der', type: 'pkcs8', key: Buffer.concat([
  Buffer.from('302e020100300506032b657004220420', 'hex'), unb58(private_key.replace(/^ed25519:/, '')).subarray(0, 32)]) });
const timestamp = Math.floor(Date.now() / 1000);
const signature = b58(sign(null, Buffer.from(`auth:${seed}:${timestamp}:@owner`), key));
console.log(Buffer.from(JSON.stringify({ account_id: account, seed, pubkey: public_key, timestamp, signature, master: 'owner' })).toString('base64url'));
```

`policy-text.mjs` needs `@outlayer/sdk` 0.1.0-alpha.5 or later (`npm i @outlayer/sdk@^0.1.0-alpha.5`).

```js
// policy-text.mjs <answer.json> <ciphertext> <wallet_pubkey> — prints the policy text an approved
// keystore stated for this ciphertext and this wallet; exits 1, printing nothing, when it did not.
import { readFileSync } from 'node:fs';
import { verifyPolicyStatement } from '@outlayer/sdk';
const [file, encryptedData, walletPubkey] = process.argv.slice(2);
try {
  process.stdout.write(await verifyPolicyStatement(JSON.parse(readFileSync(file, 'utf8')), {
    walletPubkey, encryptedData,
    keystoreDaoId: process.env.KEYSTORE_DAO ?? 'dao.outlayer.near',
    rpcUrl: process.env.NEAR_RPC ?? 'https://rpc.mainnet.fastnear.com',
  }));
} catch (e) { console.error(`not the keystore's statement: ${e.message}`); process.exit(1); }
```

Save the block below as `rotate.sh`, fill in the placeholders and run `bash rotate.sh`: it
stops at the first check that fails (`set -e`), so nothing after it is built, signed or stored.
Pasted into an interactive shell, `set -e` closes that shell instead.

```bash
set -e
NET=mainnet; OWNER=alice.near        # on testnet: NET=testnet; OWNER=<the owner's .testnet account>
case $NET in
  mainnet) API=https://api.outlayer.ai;         CONTRACT=outlayer.near;    DAO=dao.outlayer.near ;;
  testnet) API=https://testnet-api.outlayer.ai; CONTRACT=outlayer.testnet; DAO=dao.outlayer.testnet ;;
esac
RPC=https://rpc.$NET.fastnear.com
export KEYSTORE_DAO=$DAO NEAR_RPC=$RPC                          # read by policy-text.mjs
export OWNER_KEY_FILE=~/.near-credentials/$NET/$OWNER.json      # the owner's own key file
tok() { node owner-token.mjs "$OWNER" "$1"; }

# Which of the owner's wallets is yours. Its seed is the one its creation link named, or
# "0", "1", … when the link named none; a named seed cannot be guessed, the owner has to know it.
for s in 0 1 2 3 4; do echo "$s: $(curl -s -H "Authorization: Bearer near:$(tok $s)" $API/wallet/v1/contract | jq -r '.account_id // .error')"; done
S=<the seed whose account is your wallet contract>; NEW=<your fingerprint>

# The policy in force, from the chain: its ciphertext from the contract, opened by the
# keystore with its statement. GET /policy is the API's copy; a rewrite built from it keeps
# whatever the API answers, a freeze it leaves out included.
ADDR=$(curl -s -H "Authorization: Bearer near:$(tok $S)" "$API/wallet/v1/address?chain=near")
WID=$(jq -r .wallet_id <<<"$ADDR"); WPK="ed25519:$(jq -r .address <<<"$ADDR")"
CUR=$(curl -s $RPC -H 'Content-Type: application/json' -d "$(jq -nc --arg c "$CONTRACT" --arg a "$(jq -nc --arg k "$WPK" '{wallet_pubkey:$k}' | base64 | tr -d '\n')" \
  '{jsonrpc:"2.0", id:1, method:"query", params:{request_type:"call_function", finality:"final", account_id:$c, method_name:"get_wallet_policy", args_base64:$a}}')" \
  | jq -r '.result.result | implode | fromjson | .encrypted_data')
curl -s -X POST -H "Authorization: Bearer near:$(tok $S)" -H 'Content-Type: application/json' \
  -d "$(jq -nc --arg e "$CUR" '{encrypted_data:$e}')" $API/wallet/v1/open-policy > opened.json
# The text the keystore stated for $CUR and $WPK; the answer's own policy_json is not read.
node policy-text.mjs opened.json "$CUR" "$WPK" > current.json
# The new policy: the one in force, its own `frozen` and webhook included, with your key as
# the wallet's only key (add other machines' fingerprints to the list to keep them).
jq --arg w "$WID" --arg h "$NEW" '{wallet_id:$w, rules, approval, capabilities,
    webhook_url, refund_addresses, frozen, authorized_key_hashes: [$h]} | with_entries(select(.value != null or .key == "rules"))' current.json > new.json
curl -s -X POST -H "Authorization: Bearer near:$(tok $S)" -H 'Content-Type: application/json' \
  -d @new.json $API/wallet/v1/encrypt-policy > encrypted.json
ENC=$(jq -r .encrypted_base64 encrypted.json)
# Before signing: the text the keystore stated for $ENC is the policy you sent, member for member.
node policy-text.mjs encrypted.json "$ENC" "$WPK" > stated.json
members() { jq -S 'del(.wallet_id, .version) | with_entries(select(.value != null and .value != false))' "$1"; }
diff <(members new.json) <(members stated.json)
curl -s -X POST -H "Authorization: Bearer near:$(tok $S)" -H 'Content-Type: application/json' \
  -d "$(jq -nc --arg e "$ENC" --arg c "$OWNER" '{encrypted_data:$e, caller:$c}')" $API/wallet/v1/sign-policy > signed.json
# A locked policy answers pending_approval: the approvers vote, and the signature is on the request after.
jq -e 'has("signature_hex")' signed.json >/dev/null \
  || { echo "locked: the approvers decide approval $(jq -r .approval_id signed.json)"; exit 1; }
ARGS=$(jq -c --arg e "$ENC" '{wallet_pubkey:("ed25519:"+.public_key_hex), encrypted_data:$e, wallet_signature:.signature_hex, version, locked, unfreeze, valid_until}' signed.json)
near contract call-function as-transaction $CONTRACT store_wallet_policy json-args "$ARGS" \
  prepaid-gas '100 Tgas' attached-deposit '0.1 NEAR' sign-as $OWNER network-config $NET sign-with-keychain send

```

`NET` picks the network: the API, the policy contract, the keystore DAO, the RPC and the key
file follow it.

### A freeze under a lock (the owner's)

`freeze_wallet` on the policy contract is the owner's instant brake. It
freezes the one entry it names: the working account's policy (the wallet's
own key) or the wallet contract's (`contract_policy_pubkey`); freezing one
leaves the other running, and each is locked or unlocked on its own. The
wallet contract's freeze is the one that stops moves made with your key. The
site's freeze freezes both in one transaction; outside the site, the owner
sends one `freeze_wallet` action per key in one transaction. While a policy is
locked, `unfreeze_wallet` on its entry is refused: its freeze is lifted by a
policy change filed with `"unfreeze": true` and that policy's `policy_of` on
`POST /wallet/v1/sign-policy`. That policy's approvers vote on it with the
rest of the change, and the lock stays. Once their
quorum is met, `GET /wallet/v1/requests/{request_id}` carries the signed write
with `unfreeze`; the owner sends `store_wallet_policy` with every field of it,
within a day of the approval's end: the signature carries `valid_until`, and the
contract refuses it after (`this policy signature expired at T`).
A freeze moves the policy's version on, so a change filed before the freeze is
out of date and is filed again. On the OutLayer site: Edit Policy, "Lift the
freeze with this change". If you are the agent, tell the owner; you do not
lift a freeze.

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
OutLayer contract, and a call of a method whose name starts with `w_execute_`,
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
| An operation of this file (`POST /wallet/contract/v1/operations`), a move to the working account included | the wallet contract's policy |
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

## 6. Without the SDK

| You have | Do |
|---|---|
| The `outlayer` CLI | `outlayer wallet-contract setup`, `sign-request` and `sign` keep your seed and make every signature; you send the HTTP requests. The `outlayer-cli` skill, "Wallet contract" |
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
  wallet has no wallet contract. Drop the flag, or finish the setup above.
- **The flag changes a name.** It gives the program no signature of the wallet
  contract; a move out of it is an operation of section 3.
