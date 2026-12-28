// One turn per process. No shell, listening port or prompt on the command line.
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const { spawn } = require('node:child_process');
const readline = require('node:readline');

function send(type, text) {
  // UE's pipe reader may split a Unicode code point across reads.
  const data = JSON.stringify({ type, text: String(text).slice(0, 32000) });
  process.stdout.write(data.replace(/[^\x00-\x7F]/g, c =>
    '\\u' + c.charCodeAt(0).toString(16).padStart(4, '0')) + '\n');
}

function command(provider, session, model) {
  const mac = process.platform === 'darwin';
  if (mac) {
    // Finder launches do not inherit the user's interactive shell PATH.
    process.env.PATH = ['/opt/homebrew/bin', '/usr/local/bin', path.join(os.homedir(), '.local', 'bin'),
      path.join(os.homedir(), '.opencode', 'bin'), process.env.PATH || '/usr/bin:/bin'].join(path.delimiter);
  }
  const modules = mac ? null : path.join(process.env.APPDATA, 'npm', 'node_modules');
  const locations = (process.env.PATH || '').split(path.delimiter).filter(p => path.isAbsolute(p));
  function find(exe, preferred) {
    const file = [preferred, ...locations.map(dir => path.join(dir, exe))].find(p => fs.existsSync(p));
    if (!file) throw new Error('Missing ' + exe + '. Install the CLI and restart the game.');
    return file;
  }
  const resume = session ? ['--resume', session] : [];
  if (provider === 'Claude Code') {
    const exe = mac ? 'claude' : 'claude.exe';
    return [find(exe, path.join(os.homedir(), '.local', 'bin', exe)),
      '--print', '--verbose', '--output-format', 'stream-json', '--permission-mode', 'acceptEdits',
      '--tools', 'Read,Glob,Grep,Write,Edit', ...resume];
  }
  if (provider === 'Codex') {
    const js = !mac && path.join(modules, '@openai', 'codex', 'bin', 'codex.js');
    const prefix = mac ? [find('codex', '/opt/homebrew/bin/codex')]
      : fs.existsSync(js) ? [process.execPath, js] : [find('codex.exe', js)];
    return [...prefix, 'exec', '--approve-for-me', '--json',
      ...(session ? ['resume', session] : []), '-'];
  }
  if (provider === 'OpenCode') {
    return [mac ? find('opencode', '/opt/homebrew/bin/opencode')
      : find('opencode.exe', path.join(modules, '@opencode', 'cli', 'bin', 'opencode.exe')),
      '--standalone', 'run', '--format', 'json', ...(model ? ['--model', model] : []),
      ...(session ? ['--session', session] : [])];
  }
  throw new Error('Unknown provider');
}

function run(request) {
  const {provider, folder, prompt, session, model} = JSON.parse(fs.readFileSync(request, 'utf8'));
  fs.unlinkSync(request);
  if (!path.isAbsolute(folder) || !fs.statSync(folder).isDirectory()) throw new Error('Project folder unavailable');
  if (session && !/^[a-zA-Z0-9_-]{1,128}$/.test(session)) throw new Error('Invalid session ID');
  const [bin, ...args] = command(provider, session, model);
  const child = spawn(bin, args, {cwd: folder, windowsHide: true, shell: false});
  let id = '', error = '', last = '', failed = false, ended = false, review = false;
  function note(text) {
    if (text && text !== last) send('message', last = text);
  }
  function tool(name, file) {
    send('tool', (name || 'Tool') + (file ? '   ' + file : ''));
  }
  function fail(text) {
    failed = true;
    send('error', String(text || 'The CLI reported an error.').slice(0, 700));
  }
  child.on('error', e => fail(e.message));
  child.stdin.on('error', () => {}); // CLI may exit before reading the prompt.
  child.stderr.setEncoding('utf8');
  child.stderr.on('data', chunk => { error = (error + chunk).slice(-1800); });
  readline.createInterface({input: child.stdout, crlfDelay: Infinity}).on('line', line => {
    let e;
    try { e = JSON.parse(line); } catch { return; }
    if (!e?.type) return;
    const token = e.thread_id || e.session_id || e.sessionID;
    if (!id && token && !e.parent_tool_use_id) send('session', id = token);
    if (e.type === 'error' || e.type === 'turn.failed') {
      fail(e.message || e.error?.data?.message || e.error?.message);
    } else if (e.type === 'assistant') {
      for (const block of e.message?.content || []) {
        if (block.type === 'text') note(block.text);
        if (block.type === 'tool_use') tool(block.name, block.input?.file_path);
      }
    } else if (e.type === 'result') {
      if (e.is_error) fail(e.result || e.subtype);
      else { note(e.result); ended = true; }
    } else if (e.type === 'item.completed') {
      const item = e.item || {};
      if (item.type === 'agent_message') note(item.text);
      else if (item.type === 'file_change') {
        const ok = item.status === 'completed';
        review ||= !ok;
        for (const change of item.changes || []) tool(ok ? change.kind : item.status, change.path);
      } else if (item.type === 'command_execution') tool('Command', item.status);
      else if (item.type === 'mcp_tool_call') tool(item.tool);
    } else if (e.type === 'turn.completed') {
      ended = true;
    } else if (e.type === 'text') {
      note(e.part?.text);
    } else if (e.type === 'tool_use') {
      const state = e.part?.state;
      tool(e.part?.tool, state?.input?.filePath || state?.title);
      if (state?.status === 'error') { review = true; note(state.error); }
    } else if (e.type === 'step_finish' && e.part?.reason === 'stop') {
      ended = true;
    }
  });
  child.on('close', code => {
    if (!failed && (code !== 0 || !id || !ended)) {
      // Avoid forwarding debug logs or environment information to the glass.
      const reason = error.match(/(?:login|log in|sign in|authenticate|unauthorized)/i)
        ? 'Sign in to the CLI in a terminal and retry.' : 'Check CLI access, project trust and model availability.';
      fail('Incomplete turn (exit ' + code + '). ' + reason);
    }
    send('end', failed ? 'Failed' : review ? 'Review' : 'Done');
    process.exitCode = failed ? 1 : 0;
  });
  child.stdin.end(prompt, 'utf8');
}
try { run(process.argv[2]); } catch (e) {
  send('error', e.message);
  send('end', 'Failed');
  process.exitCode = 1;
}
