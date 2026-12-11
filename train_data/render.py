"""Rendering of harness conversations with the Gemma 4 chat template, the way vLLM serves it.

What the harness sends (verified from the vLLM 0.19.1 wheel, `vllm/entrypoints/chat_utils.py`, and the
template `chat_template.jinja` of google/gemma-4/transformers/gemma-4-31b-it/1):
  * OpenAI-style messages; role `tool` messages are passed to the template as-is, assistant tool-call arguments
    are parsed from JSON strings to dicts, so the template renders
        <|turn>model\\n<|tool_call>call:NAME{k:<|"|>v<|"|>,...}<tool_call|><turn|>\\n
        <|turn>tool\\n{json response}<turn|>\\n
  * enable_thinking=True (`default_chat_template_kwargs`): `<|think|>` opens the system turn, no empty thought
    channel is added to the generation prompt, and thoughts are stripped from the history.
What the model generates for one turn: `<|channel>thought\\n{reasoning}<channel|><|tool_call>call:...<tool_call|>`,
followed by a stop token (ids 1, 106 and 50 = `<eos>`, `<turn|>`, `<|tool_response>`).
"""
import json, os
import jinja2
from tokenizers import Tokenizer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# GEMMA_TEMPLATE_DIR (added 2026-11-07): dir with chat_template.jinja + tokenizer.json. Default = the bf16 v1 checkpoint used for
# T1-T6b data. The served w4a16-ct model uses the newer template that ships with the QAT-unquantized checkpoint (T7 plan).
MODEL_DIR = os.environ.get('GEMMA_TEMPLATE_DIR') or os.path.join(ROOT, 'data/models/google/gemma-4/transformers/gemma-4-31b-it/1')
SYSTEM_MD = os.path.join(ROOT, 'submissions/v7_think1k/prompts/system.md')
TOOLS = json.load(open(os.path.join(ROOT, 'train_data/tools_schema.json')))
USER_TPL = open(os.path.join(ROOT, 'train_data/user_template.txt')).read()
# ADK's identity processor appends this line to the agent instruction (google/adk/flows/llm_flows/identity.py);
# the agent name comes from agent.yaml (`name: swe_baseline_agent`).
IDENTITY = 'You are an agent. Your internal name is "swe_baseline_agent".'
SYSTEM = open(SYSTEM_MD).read().strip() + '\n\n' + IDENTITY

_env = jinja2.Environment(loader=jinja2.BaseLoader())
_tpl = _env.from_string(open(os.path.join(MODEL_DIR, 'chat_template.jinja')).read())
TOK = Tokenizer.from_file(os.path.join(MODEL_DIR, 'tokenizer.json'))


def n_tokens(text):
    return len(TOK.encode(text, add_special_tokens=False).ids)


def user_prompt(repo, problem, tree_lines):
    return USER_TPL.format(repo=repo, problem=problem, tree='\n'.join(tree_lines))


def to_messages(repo, problem, tree_lines, turns):
    """turns: [{tool, args, response}] -> OpenAI-style messages (assistant turns carry only the call: thoughts are stripped from history)."""
    msgs = [{'role': 'system', 'content': SYSTEM}, {'role': 'user', 'content': user_prompt(repo, problem, tree_lines)}]
    for k, t in enumerate(turns):
        cid = f'call_{k}'
        msgs.append({'role': 'assistant', 'content': '', 'tool_calls': [
            {'id': cid, 'type': 'function', 'function': {'name': t['tool'], 'arguments': t['args']}}]})
        msgs.append({'role': 'tool', 'tool_call_id': cid, 'content': json.dumps(t['response'])})
    return msgs


def render(messages, add_generation_prompt=False, tools=None):
    return _tpl.render(messages=messages, tools=TOOLS if tools is None else tools, bos_token='<bos>',
                       add_generation_prompt=add_generation_prompt, enable_thinking=True)


def split_turns(messages):
    """Render the whole conversation once and return (full_text, [(prompt_end, call_text_end)]) offsets per assistant turn.

    The template renders each message independently of its neighbours (apart from the generation-prompt tail), so the
    prompt for assistant turn t is full[:start_of_turn_t] + '<|turn>model\\n' and its call text is the model turn body.
    """
    full = render(messages, add_generation_prompt=False)
    marker = '<|turn>model\n'
    out, pos = [], 0
    while True:
        i = full.find(marker, pos)
        if i < 0:
            break
        j = full.index('<turn|>\n', i)
        out.append((i + len(marker), j))
        pos = j
    return full, out


# ---------------------------------------------------------------------------------------------------------------
# Format B (2026-10-23, results/t4_dataset + results/runs.md row T4b_format_oracle): what the QAT server of the
# competition renders. Every call is followed, inside the SAME model turn, by its response in the native form
#     <|tool_call>call:NAME{...}<tool_call|><|tool_response>response:NAME{value:<|"|>JSON<|"|>}<tool_response|>
# and the generation prompt of the next step is just the end of that text (no `<turn|>`, no new `<|turn>model`).
# The functions above (role `tool` turns) reproduce the bf16 server of KD-0 and are kept for comparison only.
# ---------------------------------------------------------------------------------------------------------------
def to_messages_b(repo, problem, tree_lines, turns, n=None):
    """First n assistant steps (default all) as native messages: the template merges calls and responses into one turn."""
    msgs = [{'role': 'system', 'content': SYSTEM}, {'role': 'user', 'content': user_prompt(repo, problem, tree_lines)}]
    for k, t in enumerate(turns if n is None else turns[:n]):
        msgs.append({'role': 'assistant', 'content': '', 'tool_calls': [
            {'id': f'call_{k}', 'type': 'function', 'function': {'name': t['tool'], 'arguments': t['args']}}],
            'tool_responses': [{'name': t['tool'], 'response': json.dumps(t['response'])}]})
    return msgs


def render_b(messages, add_generation_prompt=False):
    text = render(messages, add_generation_prompt=add_generation_prompt)
    return text.replace('<tool_response|><|turn>model\n', '<tool_response|>')


RESP_OPEN = '<|tool_response>response:'


def step_b(repo, problem, tree_lines, turns, t):
    """(prompt, call_text) for assistant step t. prompt = everything the server has seen before step t (history without
    thoughts); call_text = the `<|tool_call>...<tool_call|>` the template renders for step t."""
    prompt = render_b(to_messages_b(repo, problem, tree_lines, turns, t), add_generation_prompt=True)
    full = render_b(to_messages_b(repo, problem, tree_lines, turns, t + 1), add_generation_prompt=False)
    assert full.startswith(prompt), 'prompt is not a prefix of the next rendering'
    tail = full[len(prompt):]
    i = tail.rfind(RESP_OPEN + turns[t]['tool'] + '{')
    assert i > 0 and tail[:i].endswith('<tool_call|>') and tail.startswith('<|tool_call>'), 'unexpected step layout'
    return prompt, tail[:i]
