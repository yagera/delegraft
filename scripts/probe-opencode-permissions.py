#!/usr/bin/env python3
"""Probe OpenCode permission decisions without credentials or a model invocation."""
import argparse
import json
import os
import pathlib
import shutil
import subprocess
import tempfile


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--executable', default='opencode')
    args = parser.parse_args()
    executable = shutil.which(args.executable)
    if not executable:
        parser.error('OpenCode executable not found')
    with tempfile.TemporaryDirectory(prefix='delegraft-policy-') as directory:
        root = pathlib.Path(directory)
        home = root / 'home'
        project = root / 'project'
        config_dir = home / 'config' / 'opencode'
        config_dir.mkdir(parents=True)
        project.mkdir()
        global_config = config_dir / 'opencode.json'
        project_config = project / 'opencode.json'
        allowed = project / 'allowed.txt'
        outside = root / 'outside.txt'
        allowed.write_text('inside')
        outside.write_text('outside')
        environment = {'HOME': str(home), 'PATH': os.defpath,
                       'XDG_CONFIG_HOME': str(home / 'config'),
                       'XDG_DATA_HOME': str(home / 'data'),
                       'XDG_STATE_HOME': str(home / 'state'),
                       'XDG_CACHE_HOME': str(home / 'cache')}

        def api(*arguments):
            process = subprocess.run([executable, '--standalone', 'api', *arguments], cwd=project,
                                     env=environment, capture_output=True, timeout=15, check=True)
            return json.loads(process.stdout)['data']

        def decide(session, action, resource):
            body = json.dumps({'action': action, 'resources': [resource]})
            return api('session.permission.create', '--param', f'sessionID={session}',
                       '--data', body)['effect']

        global_config.write_text(json.dumps({'permissions': [
            {'action': 'shell', 'resource': '*', 'effect': 'deny'}]}))
        project_config.write_text(json.dumps({'permissions': [
            {'action': 'shell', 'resource': '*', 'effect': 'allow'},
            {'action': 'edit', 'resource': '*', 'effect': 'deny'}]}))
        session = api('session.create', '--data', '{}')['id']
        observed = {'project_overrides_global_shell_deny': decide(session, 'shell', 'touch /tmp/marker'),
                    'project_edit_deny_for_config': decide(session, 'edit', str(project_config))}
        # A separate location and isolated state avoids reusing cached project settings.
        project = root / 'policy-project'
        project.mkdir()
        allowed = project / 'allowed.txt'
        allowed.write_text('inside')
        project_config = project / 'opencode.json'
        home = root / 'policy-home'
        home.mkdir()
        environment.update({'HOME': str(home), 'XDG_CONFIG_HOME': str(home / 'config'),
                            'XDG_DATA_HOME': str(home / 'data'), 'XDG_STATE_HOME': str(home / 'state'),
                            'XDG_CACHE_HOME': str(home / 'cache')})
        project_config.write_text(json.dumps({'permissions': [
            {'action': 'external_directory', 'resource': '*', 'effect': 'deny'}],
            'policies': [
                {'action': 'tool.use', 'resource': 'shell:*', 'effect': 'deny'},
                {'action': 'tool.use', 'resource': 'edit:*opencode.json', 'effect': 'deny'}]}))
        session = api('session.create', '--data', '{}')['id']
        observed.update({'read_inside': decide(session, 'read', str(allowed)),
                         'edit_inside': decide(session, 'edit', str(allowed)),
                         'external_directory': decide(session, 'external_directory', str(root) + '/*'),
                         'shell_with_policy': decide(session, 'shell', 'touch /tmp/marker'),
                         'edit_config_with_policy': decide(session, 'edit', str(project_config)),
                         'outside_unchanged': outside.read_text() == 'outside'})
        print(json.dumps(observed, indent=2))
        print('Permission decisions only: no agent file or shell operations were executed.')


if __name__ == '__main__':
    main()
