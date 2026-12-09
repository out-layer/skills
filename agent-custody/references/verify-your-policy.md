# Verify your own policy without trusting the API

> Part of the `agent-custody` skill. Read `SKILL.md` first. When fetched over HTTP the base is `https://skills.outlayer.ai/agent-custody/`.

Optional. `GET /wallet/v1/policy` is the API's reading of your policy. To check
that it is the policy on chain, read the ciphertext yourself, have the
keystore open it, and hold its answer to the keystore DAO. It covers the
policy text, its owner, freeze, version and lock; not `usage`, which only the
API counts.

1. **The key the policy is stored under.** Yours (the working account's,
   `agent`): `ed25519:` + `address` of `GET /wallet/v1/address?chain=near`
   (64 lowercase hex). Your wallet contract's (`wallet_contract`):
   `contract_policy_pubkey` of `GET /wallet/v1/contract`.
2. **The ciphertext, from the chain**, through a NEAR RPC, not the API: the
   view `get_wallet_policy({"wallet_pubkey": "<that key>"})` on `outlayer.near`
   (`outlayer.testnet`). It answers `encrypted_data`, `owner`, `frozen`,
   `version` and `locked`, or `null` when no policy is stored. `owner` must be
   your owner's account: a wallet contract's policy stored by another account
   leaves every operation refused with `403 policy_denied`.
3. **Open it** with your own `wk_`:
   `POST /wallet/v1/open-policy` with
   `{"encrypted_data": "<from step 2>", "policy_of": "agent"}` (or
   `"wallet_contract"`). The answer is the keystore's: `policy_json`,
   `keystore_public_key`, `policy_statement_signature`, `policy_hash`.
4. **Check the keystore's statement** with your own values, never the
   answer's:

```ts
import { OutlayerClient, verifyPolicyStatement } from '@outlayer/sdk';

const client = new OutlayerClient({ apiKey: process.env.OUTLAYER_API_KEY! }); // testnet: network: 'testnet'
const answer = await client.policy.open(encryptedData, 'wallet_contract'); // or 'agent'
const text = await verifyPolicyStatement(answer, {
  walletPubkey,  // step 1
  encryptedData, // step 2
  keystoreDaoId: 'dao.outlayer.near', // dao.outlayer.testnet on testnet
  rpcUrl: 'https://rpc.mainnet.fastnear.com',
});
// `text` is the policy on chain; it throws a CustodyError when the statement does not hold
```

`verifyPolicyStatement` checks the keystore's Ed25519 signature over the
statement it builds from your key, your ciphertext and the returned text, and
that the DAO approves that keystore (`is_keystore_approved`). The keystore
names the policy's key itself, so a wrong key from the API in step 1 fails
here instead of passing. Compare `text` with `GET /wallet/v1/policy`; if they
differ, plan by `text` and tell your owner.
