import lightrag.prompt
with open('prompt_keys.txt', 'w') as f:
    for k in lightrag.prompt.PROMPTS.keys():
        f.write(k + '\n')
