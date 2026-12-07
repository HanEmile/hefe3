# secrets

Update the [canonical cryptography inventory](../../docs/security/cryptography-inventory.md)
in the same change as any algorithm, recipient, identity, trust-root, or
lifecycle change. The [post-quantum migration plan](../../docs/security/post-quantum-cryptography.md)
defines the review and approval gates; it does not authorize production execution.

Edit like this:

```bash
; EDITOR=hx nix run git+https://github.com/ryantm/agenix -- -e <secret>
; ragenix --editor hx --edit lampadas_pinto_pike_ts_net_key.age
```

Rekey like this:

```bash
; cd ops/secrets
; nix run git+https://github.com/ryantm/agenix -- --rekey
; ragenix -r
```
