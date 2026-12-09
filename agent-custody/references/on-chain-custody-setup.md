# On-chain custody: the setup and your key

> Part of the `agent-custody` skill. Read `SKILL.md` and `on-chain-custody.md` first. When fetched over HTTP the base is `https://skills.outlayer.ai/agent-custody/`.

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
and what to say are in `on-chain-custody.md`, "The owner's round trips, in order".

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
