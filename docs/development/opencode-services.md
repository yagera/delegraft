# OpenCode service isolation

## Why the login conflict happened

`opencode auth login` without `--standalone` uses the managed background
service. OpenCode 2.4.4 tries to start a service on a fixed managed port
(`49374` on the affected host). The user's existing OpenCode service already
owned that port, so the second identity's login failed with:

```text
Managed service port 49374 on 127.0.0.1 is already in use
```

The failure is a service-discovery/port conflict, not an authentication
failure. Do not stop or kill the main OpenCode service: it may be serving the
current development session.

## Confirmed status: standalone login completed

The user completed interactive login with `--standalone`; `auth list` now
reports `OpenCode Personal stored`. The main managed service remained on its
original port and was not stopped or reconfigured.

## Selected approach: standalone, not a second managed service

Use a foreground/standalone server for the separate identity:

```sh
DG_ROOT="$HOME/.local/share/delegraft-identity"
chmod 700 "$DG_ROOT" 2>/dev/null || true
mkdir -m 700 -p "$DG_ROOT"/{home,config,data,state,cache}

HOME="$DG_ROOT/home" \
XDG_CONFIG_HOME="$DG_ROOT/config" \
XDG_DATA_HOME="$DG_ROOT/data" \
XDG_STATE_HOME="$DG_ROOT/state" \
XDG_CACHE_HOME="$DG_ROOT/cache" \
"$(command -v opencode)" --standalone auth login
```

`--standalone` starts a private server for that command and avoids the managed
port. On the checked host, `--standalone auth list` completed successfully while
the main service remained on `127.0.0.1:49374`; no second managed service was
created. The identity roots are private and `debug paths` reports only paths
under `$DG_ROOT`.

This is the preferred Delegraft behavior:

- authentication is standalone and temporary;
- protected execution uses `opencode run --standalone` inside the sandbox;
- no managed service, service port, PID file or socket is shared with the
  user's main OpenCode;
- each execution has its own broker socket, bridge, cgroup lease, process tree
  and cleanup;
- multiple Delegraft sessions do not share a managed service or port.

Do not run `opencode service set port` in the main environment and do not copy
the main service configuration. If a future deployment absolutely needs a
managed service, it must be scoped to one identity/XDG root with a free
per-environment port, owned lifecycle and cleanup; that is not required for the
current protected path.

## Service discovery isolation

The separate identity sets all of `HOME`, `XDG_CONFIG_HOME`, `XDG_DATA_HOME`,
`XDG_STATE_HOME` and `XDG_CACHE_HOME`. OpenCode `debug paths` then reports its
database, config, cache, state and log under the identity root. The main
OpenCode service is not contacted. `--standalone` avoids managed service
discovery; the protected adapter also starts with a cleared environment and no
`--server` URL.

## Credentials and worker exposure

The separate auth database belongs to the protected identity. A worker that can
read the identity root can read the provider credential; this is not claimed to
be credential isolation from that worker. Protect the identity root as private,
do not mount the user's main HOME/SSH/Codex/OpenCode database, and disclose that
the provider credential is worker-readable if the worker can read the identity
directory. A broker can keep a credential outside the worker only if it is
implemented as a separate trusted credential service; that is not current.

## Current authorization state

The user completed `opencode --standalone auth login` for the separate identity.
`auth list` reports `OpenCode Personal stored`; the catalog includes
`opencode/deepseek-v4.1-flash-free`. This is an authorization status, not proof
of entitlement, and not consent for live generation. The main service remains
untouched.
