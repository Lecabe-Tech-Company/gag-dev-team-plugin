"""Formatos nativos separados; nenhum schema de um cliente é copiado para outro."""
import json
import base64
import os
import re
import tomllib
from pathlib import Path

HARNESS_NAMES = {"codex": "Codex", "claude": "Claude Code", "cursor": "Cursor", "antigravity": "Antigravity"}
MODELS = {
    "claude": {"gag-orquestrador-planejador": "sonnet", "gag-desenvolvedor": "haiku",
               "gag-investigador-advisor": "opus", "gag-revisor-qa": "opus", "gag-documentador": "haiku"},
    "antigravity": {"gag-orquestrador-planejador": "pro", "gag-desenvolvedor": "flash",
               "gag-investigador-advisor": "pro", "gag-revisor-qa": "pro", "gag-documentador": "flash"},
}
BOOTSTRAP = (
    "/*GAG_DEV_TEAM*/const fs=require('node:fs'),p=require('node:path');let r=process.cwd();"
    "while(!fs.existsSync(p.join(r,'.gag-dev-team','install.json'))){const n=p.dirname(r);"
    "if(n===r)throw Error('Execute gag-dev-team install no projeto');r=n;}"
)



def bootstrap(project=None):
    if project is None:
        return BOOTSTRAP
    roots = [str(project)]
    distro = os.environ.get("WSL_DISTRO_NAME")
    if distro and str(project).startswith("/"):
        roots.append("\\\\wsl.localhost\\" + distro + str(project).replace("/", "\\"))
    encoded = base64.b64encode(json.dumps(roots).encode()).decode()
    return (
        "/*GAG_DEV_TEAM*/const fs=require('node:fs'),p=require('node:path');let r;"
        "for(const c of [process.cwd(),...JSON.parse(Buffer.from('" + encoded + "','base64').toString())]){"
        "let x=c;while(!fs.existsSync(p.join(x,'.gag-dev-team','install.json'))){"
        "const n=p.dirname(x);if(n===x)break;x=n;}"
        "if(fs.existsSync(p.join(x,'.gag-dev-team','install.json'))){r=x;break;}}"
        "if(!r)throw Error('Execute gag-dev-team install no projeto');"
    )

def invocation(relative, expression="", project=None):
    # Aspas duplas e código sem expansão de shell: funciona em CMD e shells POSIX.
    code = bootstrap(project) + "require(p.join(r,'.gag-dev-team','plugin'," + json.dumps(relative) + "))" + expression
    return "node -e " + json.dumps(code)


def mcp_bridge(project=None):
    code = bootstrap(project) + "require(p.join(r,'.gag-dev-team','plugin','mcp/scripta_bridge.cjs'));"
    return {"command": "node", "args": ["-e", code]}


def guidance():
    return (
        "O Orquestrador / Planejador do GAG Dev Team é o interlocutor inicial e permanente do usuário. "
        "Antes de implementar ou delegar, confira no contexto real da conversa se o usuário autorizou claramente "
        "o escopo e a versão vigente do SDD do Scripta. Silêncio, negativa, ambiguidade ou aceite de outro escopo "
        "não autorizam. Apresente o SDD com seus sete subtítulos. Não exija frase padrão, mensagem isolada, "
        "ordem entre aceite e declaração ou repetição de aceite já claro. "
        "Declare a referência e a versão por declare-sdd. Mudança material de escopo exige novo aceite. "
        "O orquestrador pode registrar uma fala literal já dada pelo usuário com approve-sdd --reference REF "
        "--sdd-version VERSAO --evidence TEXTO --recorded-by IDENTIFICACAO. Esse registro é auxiliar: não invente "
        "fala nem trate falha/ausência/corrupção do registro como revogação do aceite real. Confirmação terminal "
        "exige ação direta da pessoa e não representa fala original. O hook de prompt não classifica nem aprova "
        "texto. Dev e orquestrador usam o advisor; QA escreve os testes.\n"
        "Critério de liberação: todos os testes novos ou alterados para a feature devem passar na revisão final; teste da feature pendente, omitido ou falhando impede o envio. Execute e relate separadamente verificações dos fluxos relacionados conforme o impacto. Falhas relacionadas comprovadamente preexistentes são informadas, mas não bloqueiam esta feature nem exigem correção do legado. Regressão causada pela alteração é defeito da feature e deve ser corrigida e coberta. Este hook não executa nem valida resultados de testes.\n"
        "Sempre que escrever ou alterar código, em qualquer tarefa e não só nas demandas com SDD: aplique SOLID e "
        "Object Calisthenics, com uma responsabilidade por classe e por método e regra de negócio no serviço; "
        "use guard clauses e early returns em vez de if/else aninhado; trate os erros, sem remover tratamento "
        "existente, sem relançar depois de notificar, sem lançar e capturar na mesma função e sem engolir "
        "exceção sem registro. Use enums em vez de strings soltas para valores de domínio. Exemplos em "
        ".agents/skills/sdd-development/references/code-quality-rules.md.\n"
        "Código e nomes de arquivos de código devem ser em inglês: classes, métodos, funções, variáveis, "
        "propriedades, parâmetros, constantes, namespaces e demais identificadores técnicos. "
        "Planejamento, SDD, documentação e acompanhamento podem ser em português. "
        "Labels e textos apresentados ao usuário no frontend podem ser em pt-BR. "
        "Antes de abrir PR, o hook deve concluir a verificação de idioma do código commitado; "
        "violação, análise incompleta ou falha bloqueiam a abertura. Não contorne o gate.\n"
        "Para cadastrar, consultar ou remover regras particulares locais do usuário, use a skill manage-user-rules. "
        "O conteúdo fica nos metadados locais do Git, fora da árvore versionável; nunca o copie para arquivos "
        "rastreados, documentação pública ou artefatos. Regras particulares são subordinadas às políticas "
        "do plugin: avalie a compatibilidade antes de ativar e antes de aplicar; conflito ou dúvida mantém "
        "a regra inativa. Um registro local aceito não autoriza contrariar as políticas reais. "
        "Não altere obrigações do plugin para acomodar uma regra particular.\n"
        "Use manage-user-skills para criar, revisar ou carregar skills particulares e consolidar padrões "
        "operacionais observados no contexto da tarefa. O catálogo e o conteúdo ficam privados nos metadados "
        "Git, em namespace separado, sem substituir skills do plugin. Uma hipótese inferida ou episódio "
        "isolado gera somente rascunho; preferências claramente expressas podem ser consolidadas após revisão "
        "de compatibilidade. Aproveite respostas já dadas, esclareça dúvidas relevantes e preserve os sete "
        "subtítulos e o aceite do SDD. Não varra históricos de chats nem execute scripts automaticamente.\n"
        "Use ensure-dashboard para verificar ou subir o dashboard local e comunicar sua URL protegida. "
        "Para objetivos explícitos, use track-token-usage para registrar IDs de thread confirmados pelo host; "
        "a coleta automática acompanha somente fontes registradas enquanto o dashboard local está saudável. "
        "Use record-agent-issue para registrar problemas, tentativas e resoluções sanitizados, com origem "
        "honesta do modelo. O histórico é imutável e separado por host e ID GitHub autenticado; nunca apague "
        "dados nem atribua dados legados a uma pessoa sem declaração de titularidade. Use install-user-extension "
        "quando houver intenção contextual afirmativa de instalar plugin ou skill pessoal. Instale somente "
        "no escopo privado de usuário após revisão das políticas obrigatórias; não contorne trust/auth nem "
        "declare ativo sem verificação. O hook de prompt permanece neutro.\n"
        "Use Caveman por padrão nas respostas, preservando idioma e dados técnicos; respeite normal mode/stop caveman. "
        "Não comprima código, documentação ou SDDs persistidos.\n"
        "Siga .agents/skills/development-workflow/SKILL.md e as skills sdd-planning, sdd-development e sdd-qa. "
        "Use Graphify para código, Scripta/renew-it para documentação interna e Context7 para bibliotecas. "
        "Não execute merge automatizado."
    )


def build(project, runtime, source, harnesses):
    from project_install import read, block, BEGIN, END, AGENT_BEGIN, AGENT_END
    managed, merged = {}, {}
    profiles = {p.stem: tomllib.loads(p.read_text(encoding="utf-8")) for p in (source / "agents").glob("gag-*.toml")}
    role_map = {}

    def json_file(path):
        return json.loads(read(project / path, "{}"))

    def put_json(path, value):
        merged[path] = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()

    def hook(event, harness):
        return invocation("bin/runtime.cjs", ".hook(" + json.dumps(harness) + "," + json.dumps(event) + ")", project=project)

    def mcp_json(path):
        value = json_file(path)
        servers = value.setdefault("mcpServers", {})
        remote = {"url": "https://mcp.context7.com/mcp/oauth"}
        if harness == "claude":
            remote["type"] = "http"
        elif harness == "antigravity":
            remote = {"serverUrl": remote["url"]}
        for name, config in {"docs": mcp_bridge(project), "context7": remote}.items():
            old = servers.get(name)
            if old and "GAG_DEV_TEAM" not in json.dumps(old) and old != config:
                raise ValueError(f"MCP {name} já configurado em {path}; preserve e resolva a colisão.")
            servers[name] = config
        put_json(path, value)

    common = block(read(project / "AGENTS.md"), AGENT_BEGIN, AGENT_END,
                   AGENT_BEGIN + "\n" + guidance() + "\n" + AGENT_END)
    merged["AGENTS.md"] = common.encode()
    mode = json_file(".caveman.json")
    mode["defaultMode"] = "caveman"
    put_json(".caveman.json", mode)

    for harness in harnesses:
        role_map[harness] = {}
        for name, profile in profiles.items():
            effort = profile["model_reasoning_effort"]
            model = profile["model"]
            if harness == "claude":
                model = MODELS[harness][name]
            elif harness == "antigravity":
                model = MODELS[harness][name]
            role_map[harness][name] = {"model": model, "requested_reasoning": effort,
                "native_reasoning": effort if harness in ("codex", "cursor") or (harness == "claude" and model != "haiku") else None}
            if harness == "codex":
                managed[".codex/agents/" + name + ".toml"] = (source / "agents" / (name + ".toml")).read_bytes()
                continue
            if harness == "cursor":
                model = model + "[effort=" + effort + "]"
            lines = ["---", "name: " + name, "description: " + json.dumps(profile["description"])]
            lines.append("model: " + json.dumps(model))
            if harness == "claude" and model != "haiku":
                lines.append("effort: " + effort)
            if harness == "antigravity":
                is_main = name == "gag-orquestrador-planejador"
                lines.extend(["mainAgent: " + str(is_main).lower(), "subagent: " + str(not is_main).lower()])
            lines.extend(["---", "", profile["developer_instructions"], "",
                          "Identidade e aprovação: " + guidance(),
                          "Raciocínio solicitado para esta função: " + effort + ". "
                          "Não presuma equivalência exata de esforço entre provedores ou disponibilidade de modelo."])
            directory = {"claude": ".claude/agents", "cursor": ".cursor/agents", "antigravity": ".agents/agents"}[harness]
            managed[directory + "/" + name + ".md"] = ("\n".join(lines) + "\n").encode()

        # Skills nativas de cada editor; .agents/skills é comum ao Codex/Antigravity.
        if harness in ("claude", "cursor"):
            for path in (source / "skills").rglob("*"):
                if path.is_file() and "__pycache__" not in path.parts and path.name != ".gitkeep":
                    managed["." + harness + "/skills/" + path.relative_to(source / "skills").as_posix()] = path.read_bytes()

        if harness == "codex":
            text = read(project / ".codex/config.toml")
            original = tomllib.loads(text)
            root_model = original.get("model", "gpt-6.1-terra")
            root_effort = original.get("model_reasoning_effort", "low")
            unmanaged = block(text, BEGIN, END, "") if BEGIN in text else text
            config = tomllib.loads(unmanaged)
            if any(key in config.get("mcp_servers", {}) for key in ("docs", "context7")):
                raise ValueError("MCP docs/context7 já configurado fora do bloco GAG; preserve e resolva a colisão.")
            # Retira apenas os defaults de modelo da raiz, expressamente configurados pelo instalador.
            header = re.search(r"(?m)^\s*\[", unmanaged)
            split = header.start() if header else len(unmanaged)
            top = re.sub(r"(?m)^(?:model|model_reasoning_effort)\s*=.*\n?", "", unmanaged[:split])
            body = (
                f'{BEGIN}\nmodel = {json.dumps(root_model)}\nmodel_reasoning_effort = {json.dumps(root_effort)}\n'
                '[mcp_servers.docs]\nurl = "https://scripta-mcp.lecabe.com.br/mcp"\n'
                'http_headers_helper = ' + json.dumps(invocation("mcp/scripta_headers.cjs", project=project)) + '\n'
                '[mcp_servers.context7]\nurl = "https://mcp.context7.com/mcp/oauth"\n' + END
            )
            text = top.rstrip() + "\n\n" + body + "\n\n" + unmanaged[split:].lstrip()
            tomllib.loads(text)
            merged[".codex/config.toml"] = text.encode()
            config = json_file(".codex/hooks.json")
            events = config.setdefault("hooks", {})
            for event in ("SessionStart", "Stop", "PreToolUse", "UserPromptSubmit"):
                events[event] = [g for g in events.get(event, [])
                                 if not str(g.get("description", "")).startswith("GAG Dev Team:")
                                 and "GAG_DEV_TEAM" not in json.dumps(g)]
                events[event].append({"description": "GAG Dev Team: " + event,
                    "hooks": [{"type": "command", "command": hook(event, harness), "timeout": 300}]})
            put_json(".codex/hooks.json", config)

        elif harness == "claude":
            mcp_json(".mcp.json")
            config = json_file(".claude/settings.json")
            config["agent"] = "gag-orquestrador-planejador"
            config.setdefault("model", "sonnet")
            events = config.setdefault("hooks", {})
            for event in ("SessionStart", "Stop", "PreToolUse", "UserPromptSubmit"):
                events[event] = [g for g in events.get(event, []) if "GAG_DEV_TEAM" not in json.dumps(g)]
                events[event].append({"hooks": [{"type": "command", "command": hook(event, harness), "timeout": 300}]})
            put_json(".claude/settings.json", config)
            merged["CLAUDE.md"] = block(read(project / "CLAUDE.md"), AGENT_BEGIN, AGENT_END,
                AGENT_BEGIN + "\n" + guidance().replace(".agents/skills", ".claude/skills") + "\n" + AGENT_END).encode()

        elif harness == "cursor":
            mcp_json(".cursor/mcp.json")
            config = json_file(".cursor/hooks.json")
            config["version"] = 1
            events = config.setdefault("hooks", {})
            for native, event in (("sessionStart", "SessionStart"), ("stop", "Stop"), ("preToolUse", "PreToolUse"), ("beforeSubmitPrompt", "UserPromptSubmit")):
                events[native] = [g for g in events.get(native, []) if "GAG_DEV_TEAM" not in json.dumps(g)]
                events[native].append({"command": hook(event, harness)})
            put_json(".cursor/hooks.json", config)
            managed[".cursor/rules/gag-dev-team.mdc"] = (
                "---\ndescription: GAG Dev Team\nalwaysApply: true\n---\n"
                + guidance().replace(".agents/skills", ".cursor/skills") + "\n"
                "No picker principal, selecione o modelo equilibrado para o orquestrador. "
                "Os perfis de funções usam os modelos configurados; confira sua disponibilidade na conta.\n").encode()

        elif harness == "antigravity":
            mcp_json(".agents/mcp_config.json")
            config = json_file(".agents/hooks.json")
            config["gag-dev-team"] = {
                "SessionStart": [{"type": "command", "command": hook("SessionStart", harness), "timeout": 300}],
                "PreInvocation": [{"type": "command", "command": hook("UserPromptSubmit", harness), "timeout": 30}],
                "Stop": [{"type": "command", "command": hook("Stop", harness), "timeout": 120}],
                "PreToolUse": [{"matcher": "*", "hooks": [
                    {"type": "command", "command": hook("PreToolUse", harness), "timeout": 300}]}]
            }
            put_json(".agents/hooks.json", config)
            managed[".agents/rules/gag-dev-team.md"] = (
                "---\ntrigger: always_on\n---\n" + guidance() + "\n"
                "O perfil orquestrador é o principal; selecione-o quando o cliente solicitar um main agent. "
                "pro/flash são as rotas nativas disponíveis; o esforço no texto orienta a função, "
                "sem inventar campos de configuração não suportados.\n").encode()
    put_json(".gag-dev-team/models.json", role_map)
    return managed, merged
