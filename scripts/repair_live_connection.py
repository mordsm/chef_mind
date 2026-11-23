"""Rotate the Chef connector and synchronize its existing permanent gateway."""
import os

import cloudflare_keepalive as connector


def main():
    os.environ['NODE_USE_SYSTEM_CA'] = '1'
    os.environ['XDG_CONFIG_HOME'] = str(connector.RUNTIME / 'cloudflare-config')
    os.environ['WRANGLER_SEND_METRICS'] = 'false'
    state = connector.json.loads(connector.STATE.read_text(encoding='utf-8-sig'))
    connector.status('repairing_origin')
    state = connector.restart(state)
    print('Connector passed origin health check', flush=True)
    connector.synchronize(state['url'])
    if not connector.healthy(connector.PUBLIC):
        raise RuntimeError('Permanent gateway health check failed')
    connector.status('connected', origin=state['url'])
    print('Permanent gateway passed health check', flush=True)


if __name__ == '__main__':
    main()
