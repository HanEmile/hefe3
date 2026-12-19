# medano

## ZFS unlock

The fleet unlock flow answers systemd's initrd password prompts for both `rpool`
and `grave` over the dedicated initrd SSH listener. The normal and initrd SSH
identities are distinct and both persist under `/keep/etc/ssh`.

For an attended unlock, connect with a TTY and enter the pool passphrase when
prompted:

```sh
ssh -tt -p 2222 root@95.217.35.60
# The forced `systemctl default` command services the password prompts and
# returns after initrd.target is reached.
```

If `grave` was already imported but is still locked in the running system, load
its existing key and remount/re-export its datasets:

```sh
zfs load-key grave
zfs mount -a
zfs share -a
exportfs -ra
```
