# Instruções do GAG Dev Team Plugin

## Regras particulares locais

Use `ensure-dashboard` para verificar/subir o acompanhamento local e comunicar a URL protegida. Use `record-agent-issue` para problemas, tentativas e resoluções sanitizados com origem honesta do modelo. Os novos dados ficam em `<git-common-dir>/gag-dev-team/users/<host>/<github-id>--<initial-login>/projects/<project-id>/`, separados por conta autenticada e projeto; eventos, versões e cache de runtime têm diretórios próprios. Nunca apague histórico; correções, resoluções e desativações são novos eventos. Dados compartilhados da v0.4 são legado preservado e só podem ser associados após declaração explícita de titularidade, preservando o original e reavaliando o conteúdo contra as políticas atuais.

Use `install-user-extension` para pedidos afirmativos contextuais de instalação pessoal. Plugins e skills particulares ficam no perfil privado da máquina, fora de qualquer árvore versionável, com referências privadas por projeto. Revise contra as políticas obrigatórias antes de ativar; não substitua skills do plugin, contorne trust/auth ou declare carregamento sem evidência. O hook de prompt não classifica intenção nem autoriza ações.

Use a skill `manage-user-rules` para cadastrar, consultar ou remover regras particulares. O armazenamento atual fica sob a identidade autenticada e o projeto nos metadados locais do Git, fora da árvore versionável; conteúdo não deve ser copiado para arquivos rastreados, documentação pública ou pacotes. Os diretórios compartilhados da v0.4 são legado e não pertencem automaticamente à conta atual. Regras particulares nunca substituem obrigações do plugin. Antes de ativar e aplicar, confira a compatibilidade com as políticas vigentes; conflito ou dúvida mantém a regra inativa. Um recibo de revisão local não concede autoridade sobre as políticas reais.

Use `manage-user-skills` para skills particulares armazenadas no perfil privado da conta autenticada. O catálogo tem namespace próprio e carrega o conteúdo somente quando pertinente; referências e versões permanecem privadas. Padrões operacionais podem gerar rascunhos locais; não transforme uma hipótese ou episódio isolado em preferência permanente. Consolide preferências expressas pelo usuário, esclareça incertezas e preserve as políticas do plugin. A personalização de entrevistas, comunicação e prevenção de erros não autoriza varrer chats, executar scripts automaticamente ou dispensar SDD/QA/gates. Extensões de terceiros seguem armazenamento pessoal fora de qualquer repositório Git e o estado ativo só é informado quando comprovado.

## Idioma do código

Código, nomes de arquivos de código e identificadores técnicos devem ser em inglês. Planejamento, SDD, documentação e acompanhamento podem ser em português; labels e textos do frontend podem ser em pt-BR. O hook de abertura de PR deve negar código fora da regra e verificações incompletas. Consulte a seção 13 de `skills/development-workflow/SKILL.md`.

Para esta checagem, o bit executável, sozinho, não transforma `.env.example` nem `composer.lock` em código; valores e metadados desses arquivos não precisam estar em inglês. A exceção vale apenas para esses nomes exatos. Preserve a checagem quando a extensão indicar código ou o arquivo tiver shebang, mesmo que o nome pareça de configuração.

Este repositório fonte oficial usa `master`: crie worktree a partir de `origin/master` e PR para `master`. A exigência de `stage/prod` abaixo aplica-se aos projetos atendidos pelo plugin.

## Qualidade de todo código escrito

Vale para qualquer código que o agente escreva ou altere, em qualquer tarefa, e não só nas demandas com SDD:

- **SOLID e Object Calisthenics:** uma responsabilidade por classe e por método; regra de negócio, transação e validação de domínio no serviço, não em página, controller ou action; um nível de indentação por método sempre que possível; nomes que dizem o que o código faz.
- **Early return:** trate primeiro os casos inválidos, vazios ou já resolvidos com guard clauses e retorne. Não aninhe `if/else` quando um retorno antecipado deixa o caminho principal reto. Não use `else` depois de um `return`.
- **Tratamento de erros:** não remova tratamento existente sem substituto equivalente. Em código chamado pela tela, trate, mostre a mensagem e retorne; não relance depois de notificar. Não lance e capture na mesma função. Trate o erro específico antes do genérico e registre a falha inesperada; nunca engula exceção em silêncio. `throw` fica no serviço, para recusar a operação, e na fronteira de confiança.
- **Enums em vez de strings soltas** para valores de domínio, procurando primeiro um enum existente.

Os exemplos de errado e certo estão em [skills/sdd-development/references/code-quality-rules.md](skills/sdd-development/references/code-quality-rules.md).

## Fontes de consulta

- Para localizar código, símbolos, dependências e relações, use Graphify primeiro. Consulte o grafo e depois confirme os arquivos e linhas indicados. Se faltar grafo, gere-o localmente com `graphify extract . --code-only`.
- Para documentação, regras, decisões, especificações e guias do sistema Renew IT, pesquise no MCP do Scripta, projeto `renew-it`. Não use Graphify como substituto dessa documentação.
- Siga o fluxo do time em [skills/development-workflow/SKILL.md](skills/development-workflow/SKILL.md) nas demandas do Renew IT.
- Antes de abrir PRs por este agente, use `gh pr create` isolado, com destino stage/prod explícito e workdir no worktree da feature, permitindo executar o gate Graphify. Não contorne o hook por outras ferramentas ou wrappers.


- Para documentação técnica de bibliotecas e frameworks, use Context7 e confira a versão. A documentação interna do sistema continua no Scripta.
- Os cinco perfis do time estão em agents/ e suas cópias nativas em .codex/agents/. A skill setup-team instala os perfis em outros projetos. As responsabilidades detalhadas ainda serão definidas pelo usuário; não crie regras adicionais nem troque os modelos configurados silenciosamente.

- O planejamento do Orquestrador / Planejador é orientado a SDD. Use a skill [sdd-planning](skills/sdd-planning/SKILL.md) e preserve os sete subtítulos obrigatórios do modelo.

- O dev deve seguir a skill [sdd-development](skills/sdd-development/SKILL.md). O SDD fica no Scripta: o orquestrador entrega a referência e a versão ao time; o dev solicita quando faltar e todos os agentes confirmam o próprio acesso.
- Dev e orquestrador usam gag-investigador-advisor como braço direito orientador. Preserve as versões em contexto após conferir composer.json e as fontes complementares; a base declarada é Filament v5, Laravel 12 e PHP 8.4.27.
- Para cada página, componente ou ação Filament, consulte a documentação do tópico no Filament v5 e prefira recursos nativos. CSS personalizado embutido em páginas é proibido e exige reprovação do PR pelo QA; respeite o CSS global.
- Cada feature fica em seu próprio módulo, seguindo monólito modular MVC com serviços, SOLID e Object Calisthenics.

- O Revisor / QA implementa e mantém os testes da demanda, seguindo a skill [sdd-qa](skills/sdd-qa/SKILL.md). O dev não cria nem altera testes; ele implementa/corrige a aplicação e pode executar testes existentes.
- Testes devem cobrir cenários relevantes para segurança, qualidade e regressão, sem enfraquecer verificações para obter verde.
- Antes do PR, todos os testes novos ou alterados para a feature devem passar no estado final; teste da feature pendente, omitido ou falhando impede o envio. Execute e relate em separado verificações dos fluxos relacionados conforme o impacto. Falhas relacionadas comprovadamente preexistentes devem ser informadas, mas não bloqueiam esta feature nem exigem correção de legado. Regressão causada pela alteração é defeito da feature e deve ser corrigida e coberta.

- Use a skill caveman por padrão em toda solicitação/resposta, preservando português, dados técnicos e instruções explícitas. Respeite stop caveman/normal mode. Não comprima SDDs, documentação, código ou outros artefatos persistidos.

## Orquestração e aprovação

- O Orquestrador / Planejador é sempre o interlocutor inicial e permanente do usuário; especialistas recebem tarefas dele.
- Antes de desenvolver, consulte no contexto real da conversa se o usuário autorizou claramente o escopo e a versão vigente do SDD apresentado. Silêncio, negativa, ambiguidade ou aceite de outro escopo não autorizam. Não exija frase padrão, mensagem isolada, ordem entre aceite e declaração ou repetição de aceite já claro. Mudança material de escopo exige novo aceite.
- declare-sdd identifica o SDD vigente no registro local. O orquestrador pode registrar, por approve-sdd --evidence e --recorded-by, a fala literal do usuário e quem a registrou. Registro é evidência auxiliar, não autorização técnica: ausência, corrupção ou falha não revoga aceite real nem exige repeti-lo. Não invente evidência. Confirmação terminal só registra uma resposta sim/não dada diretamente por uma pessoa.
- Hook de prompt não classifica intenção nem aprova texto automaticamente. A autorização continua sendo responsabilidade contextual do orquestrador. A checagem Graphify de PR deve executar independentemente do estado de aprovação local.
- Instalações e atualizações usam a última release estável oficial. Preserve credenciais e configurações do projeto. Cada merge manual na master publica uma release pela CI; merges automatizados continuam proibidos.
