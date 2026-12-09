"""Runs the Python sample of agent-custody/references/on-chain-custody-signing.md against
custody-core's test vectors: every fenced python block of the reference marked
`# sample` is loaded as one module and held to the vectors.

Run: scripts/check-custody-samples.sh
"""
import base64, hashlib, json, os, re, stat, sys, tempfile, types

reference, vectors = sys.argv[1], sys.argv[2]
blocks = re.findall(r"```python\n# sample\n(.*?)```", open(reference).read(), re.S)
assert blocks, "the reference has no python block marked `# sample`"
s = types.ModuleType("sample")
exec("\n".join(blocks), s.__dict__)

ld = lambda name: json.load(open(f"{vectors}/{name}.json"))
checks = 0


def ok(condition, what):
    global checks
    checks += 1
    assert condition, what


def refuses(call, what):
    try:
        call()
    except Exception:
        return ok(True, what)
    ok(False, what)


AGENT, TEE = b"NEAR_WALLET_TWO_KEY_ML_DSA_65/V1/AGENT", b"NEAR_WALLET_TWO_KEY_ML_DSA_65/V1/TEE"
verify = lambda public, signature, data: s.mldsa.MLDSA65PublicKey.from_public_bytes(public).verify(signature, data)

# keys.json: both keys from their seeds, and the agent's seed from the owner's signature
k = ld("keys")
for who in ("tee", "agent"):
    key = s.agent_key(bytes.fromhex(k[who]["seed"]))
    ok(hashlib.sha256(s.public_key(key)).hexdigest() == k[who]["public_key_sha256"], f"{who}: public key")
    ok(s.key_hash(s.public_key(key)).hex() == k[who]["key_hash"], f"{who}: key hash")
ok(s.agent_key_message(k["owner"], k["wallet_id"]) == k["agent"]["nep413_message"], "the agent key's message")
ok(s.agent_seed(bytes.fromhex(k["agent"]["signature"]), k["owner"], k["wallet_id"]).hex() == k["agent"]["seed"], "agent seed")

# messages.json: the request's hash, the halves, the proof's length
m = ld("messages")
agent, tee = s.agent_key(bytes.fromhex(m["agent_seed"])), s.agent_key(bytes.fromhex(m["tee_seed"]))
agent_hash, tee_hash = s.key_hash(s.public_key(agent)), s.key_hash(s.public_key(tee))
ok((agent_hash + tee_hash).hex() == m["public_key"], "the pair")
for case in m["cases"]:
    name, message, digest = case["name"], case["message"], bytes.fromhex(case["hash"])
    ok(s.message_hash(message) == digest, f"{name}: hash")
    half = s.agent_half(agent, message)
    verify(s.unb64(half["public_key"], 1952), s.unb64(half["signature"], 3309), AGENT + digest)
    tee_half = {"public_key": s.b64(s.public_key(tee)), "signature": s.b64(tee.sign(TEE + digest))}
    ok(s.tee_half_ok(message, tee_half, tee_hash), f"{name}: the enclave's half")
    ok(not s.tee_half_ok(message, tee_half, agent_hash), f"{name}: the enclave's half under another hash")
    ok(not s.tee_half_ok(message, half, agent_hash), f"{name}: the agent's half is not the enclave's")
    ok(not s.tee_half_ok(message, {**tee_half, "extra": 1}, tee_hash), f"{name}: a half with another field")
    ok(len(json.dumps({"agent": half, "tee": tee_half}, separators=(",", ":"))) == 14113, f"{name}: proof length")

# proofs.json: the vectors' own halves verify under the sample's prefixes
p = ld("proofs")
valid = next(c for c in p["built"] if c["valid"])
for role, prefix in (("agent", AGENT), ("tee", TEE)):
    half = valid[role]
    if isinstance(half, dict) and "public_key" in half:
        verify(s.unb64(half["public_key"], 1952), s.unb64(half["signature"], 3309), prefix + bytes.fromhex(p["hash"]))
        checks += 1

# agent_request.json: the signed bytes, the vector's signature, the headers
r = ld("agent_request")
key = s.agent_key(bytes.fromhex(r["agent_seed"]))
ok(s.b64(s.public_key(key)) == r["agent_public_key"], "the request's key")
for case in r["cases"]:
    args = (case["wallet_contract"], case["method"], case["path"], case["body"])
    signed = s.request_bytes(*args, case["timestamp"], bytes.fromhex(case["nonce"]))
    ok(signed.hex() == case["signed_bytes"], "request bytes")
    verify(s.public_key(key), s.unb64(case["signature"], 3309), signed)
    headers = s.signed_headers(key, *args)
    ok(len(headers["x-agent-signature"]) == 4412, "header length")
    verify(s.public_key(key), s.unb64(headers["x-agent-signature"], 3309), s.request_bytes(
        *args, int(headers["x-agent-timestamp"]), bytes.fromhex(headers["x-agent-nonce"])))

# seal.json: the one-time key, its hash, and what the seal opens to
v = ld("seal")
secret, public, to = s.one_time_key(bytes.fromhex(v["recipient_secret"]))
ok(public == v["recipient_public_key"], "one-time public key")
ok(to == v["recipient_key_hash"], "the link's `to`")
signature, signer = s.open_sealed(secret, v["sealed"], v["wallet_id"])
ok(signature.hex() == v["owner_signature"] and signer.hex() == v["owner_public_key"], "the opened seal")
ok(s.agent_seed(signature, v["owner"], v["wallet_id"]).hex() == v["agent_seed"], "the seal's seed")
refuses(lambda: s.open_sealed(secret, v["sealed"], "another-wallet"), "a seal for another wallet")
refuses(lambda: s.open_sealed(bytes(32), v["sealed"], v["wallet_id"]), "a seal to another key")
other = bytearray(base64.b64decode(v["sealed"])); other[0] = 3
refuses(lambda: s.open_sealed(secret, base64.b64encode(bytes(other)).decode(), v["wallet_id"]), "another format byte")

# nep413_agent_key_vector.json: the owner's signature, the seed and the key that follow
n = ld("nep413_agent_key_vector")
owner_key, owner_signature = bytes.fromhex(n["owner_public_key_hex"]), bytes.fromhex(n["signature_hex"])
ok(s.nep413_ok(owner_key, owner_signature, n["owner"], n["wallet_id"]), "NEP-413")
ok(not s.nep413_ok(owner_key, owner_signature, "bob.near", n["wallet_id"]), "NEP-413 of another owner")
ok(not s.nep413_ok(owner_key, owner_signature, n["owner"], "another-wallet"), "NEP-413 of another wallet")
seed = s.agent_seed(owner_signature, n["owner"], n["wallet_id"])
ok(seed.hex() == n["agent_seed"], "the seed of the signature")
ok(s.key_hash(s.public_key(s.agent_key(seed))).hex() == n["agent_key_hash"], "the key of the signature")

# statement.json: the text the keystore signed
t = ld("statement")
ok(s.tee_statement(t["dao"], t["scope"], t["wallet_id"], t["tee_hash"]).decode() == t["text"], "the statement's text")

# deterministic.json: the 0s address of every case on this standard's build
d = ld("deterministic")
mine = [c for c in d["cases"] if bytes.fromhex(c["code_hash_hex"]) == s.BUILD]
ok(mine, "deterministic.json has a case on the sample's build")
for case in mine:
    pair = bytes.fromhex(case["pair"])
    ok(s.zero_s_account(pair[:32], pair[32:]) == case["account_id"], f"0s address: {case['name']}")
# base58: the build's code hash both ways, and leading zero bytes kept
ok(s.unb58("7kAGM1qsPXaU2dL7vaUxwM3K4UhHmsq68HPtpbuUvga9") == s.BUILD, "base58 of the build's code hash")
ok(s.b58(s.BUILD) == "7kAGM1qsPXaU2dL7vaUxwM3K4UhHmsq68HPtpbuUvga9", "the build's code hash in base58")
ok(s.unb58(s.b58(b"\0\0" + s.BUILD)) == b"\0\0" + s.BUILD, "leading zero bytes in base58")
ok(s.keccak256(b"").hex() == "c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470", "Keccak-256 of nothing")

# one request per operation id: the record is on disk, and a second request is refused
first, second = m["cases"][0]["message"], m["cases"][1]["message"]
with tempfile.TemporaryDirectory() as records:
    ok(s.sign_once(records, "alice.near", "pay-1", first), "the first request under an id")
    ok(s.sign_once(records, "alice.near", "pay-1", first), "the same request again")
    ok(not s.sign_once(records, "alice.near", "pay-1", second), "another request under the id")
    ok(s.sign_once(records, "alice.near", "pay-2", second), "another id")
    ok(s.sign_once(records, "bob.near", "pay-1", second), "another wallet contract's id")
    ok(len(os.listdir(records)) == 3, "one record per account and id")
    ok(all(stat.S_IMODE(os.stat(os.path.join(records, name)).st_mode) == 0o600 for name in os.listdir(records)), "records are the owner's only")

# freshness
ok(s.is_fresh({"created_at_ns": "1000000000000"}, now=1000 + 599), "599 seconds old")
ok(not s.is_fresh({"created_at_ns": "1000000000000"}, now=1000 + 600), "600 seconds old")
ok(not s.is_fresh({"created_at_ns": "1000000000000"}, now=999), "from the future")

print(f"ok: {checks} checks of the Python sample against {vectors}")
