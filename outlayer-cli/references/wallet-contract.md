# The CLI as the local signer of a wallet contract (on-chain custody)

> Part of the `outlayer-cli` skill. Read `SKILL.md` first. When fetched over HTTP the base is `https://skills.outlayer.ai/outlayer-cli/`.

`outlayer wallet-contract` holds your side of on-chain custody on this
machine: it sets your ML-DSA-65 key up with the wallet's owner, keeps its
seed, and signs with it. **It sends no key anywhere, and it never asks for an
operation, sends one or relays one**: you call the API yourself and bring its
answer to `sign`. The model, the operations, the statuses and the refusals:
`https://skills.outlayer.ai/agent-custody/references/on-chain-custody.md`.

Needs the CLI 0.2.6 or later.

```bash
export OUTLAYER_NETWORK=mainnet       # or testnet: the network of your wk_ and your wallet contract
export OUTLAYER_WALLET_KEY=wk_...     # for setup and collect only

# 1. Set up. Give the printed link to the wallet's owner; the command waits for them.
outlayer wallet-contract setup --owner alice.near --wallet-id <your wallet id>     # --no-wait: print the link, return
outlayer wallet-contract collect --owner alice.near --wallet-id <your wallet id>   # after --no-wait: take the key

outlayer wallet-contract key        # your public key (base64) and its hash
outlayer wallet-contract address    # the 0s address of your key and the enclave's

# 2. Ask for an operation: sign the request, send it yourself.
echo -n '{"id":"pay-1","op":{"kind":"transfer","to":"bob.near","amount":"1000000000000000000000000"}}' > op.json
outlayer wallet-contract sign-request --method POST --path /wallet/contract/v1/operations --body op.json
# → JSON with x-agent-account, x-agent-timestamp, x-agent-nonce, x-agent-signature: send them as headers,
#   with the bytes of op.json as the body: `curl --data-binary @op.json` (`-d @op.json` drops line breaks → 401)

# 3. Save `message` and `tee_half` of the answer to files, then sign your half.
outlayer wallet-contract sign --message message.json --op op.json --tee-half tee_half.json > agent_half.json

# 4. Relay it yourself: sign-request for POST /wallet/contract/v1/operations/pay-1/relay
#    with the body {"agent_half": <agent_half.json>} in a file, then send that file with --data-binary.

outlayer wallet-contract forget     # remove the seed and the record; --setup-key also removes a pending setup's one-time key
```

- `--owner` is the owner's account and `--wallet-id` your OutLayer wallet's id
  (`wallet_id` of `GET /wallet/v1/address?chain=near` under your `wk_`), both
  as you know them from your operator or your configuration, never from an
  answer about the setup. Set `OUTLAYER_NETWORK` every time: without it
  the CLI takes `outlayer.toml` in the current directory, then the saved
  default network, then the network it was logged in to, then mainnet — and
  `OUTLAYER_WALLET_KEY` does not say its network, so a `wk_` would be sent to
  the other network's API. The owner chooses the same network at the top of
  the setup page.
- The record that you signed one request per operation id is a file under
  the CLI's home: `<home>/<network>/wallet-contract-signed/`, the home being
  `$OUTLAYER_HOME` or `~/.outlayer`. It is what stops a second request being signed for the
  same id: keep that directory on a disk that survives restarts, and use one
  home for every process that signs for this wallet contract. In a container
  with `OUTLAYER_AGENT_SEED`, mount it as a volume. `setup` and `collect` verify the
  owner's signature, the keystore's statement and the account on chain, store
  the seed, read it back, and only then tell the API to drop its sealed copy.
- `sign` reads the contract's pair from the chain and refuses, naming the
  check, unless: the request is of this wallet contract and this network; the
  key here is the contract's agent key; the request is exactly what `--op`
  builds; it is within its 600 seconds; the enclave's half verifies under the
  contract's key hash; and no other request was signed under this operation
  id. It signs `transfer`, `call`, `intents_transfer` and `withdraw`. It
  refuses `swap` and `cross_chain_withdraw`: use `@outlayer/sdk` for those.
- `--op` is the file `sign-request --body` signed. `--account <id>` names the
  wallet contract on `sign` and `sign-request`; without it the one `collect`
  wrote down is used.
- **The seed** is kept in the login keychain (macOS), the Credential Manager
  (Windows) or `~/.outlayer/{network}/agent-seed.json` with mode `0600`
  (Linux). In a container set `OUTLAYER_AGENT_SEED` (64 lowercase hex). It is
  never taken on a command line and never printed. A process running as the
  same user can read it, your own programs included: keep it outside OutLayer,
  not in OutLayer secrets.
- A lost seed is not lost funds: a new setup signed by the owner with the
  same key of theirs makes the same agent key.
