# Regras de qualidade de código com exemplos

Este guia detalha três regras obrigatórias da skill sdd-development. Elas vieram de problemas reais encontrados em revisão: valores de domínio espalhados como strings soltas, classes de página que acumulam regra de negócio e tratamento de exceção removido ou feito de forma que quebra a tela.

Os exemplos usam PHP 8.4, Laravel 12 e Filament v5, a base declarada do Renew IT. Os nomes são ilustrativos: confira no projeto os enums, serviços e helpers reais antes de usar qualquer um deles. Em cada exemplo, **Errado** mostra o padrão a evitar e **Certo** mostra o padrão esperado.

## 1. Enums em vez de strings soltas

### A regra

Um valor com significado de domínio (tipo, grupo, status, papel, situação) não pode aparecer como string literal repetida pelo código. Antes de escrever `'notebook'`, `'finished'` ou `'released'`:

1. **Procure um enum existente.** O sistema já tem enums de domínio, como `DefaultHardwareTypesEnum` (tipos de hardware padrão), `SeparationReservationEnum`, `SaleStatusEnum` e `FinishedProductStatusEnum`. Use Graphify (`graphify query`) e busca no código antes de criar outro.
2. **Reaproveite o valor do enum existente** quando o seu conceito derivar dele. PHP 8.2+ aceita `->value` de outro enum como valor de um case.
3. **Só crie um enum novo** quando o conceito não existir. Coloque-o no módulo da feature (`Modules/<Modulo>/app/Enums`).
4. **Ponha no enum a lógica que pertence ao valor**: rótulo, montagem e leitura de chave, mapeamento a partir de outro dado. Assim ela não se repete em cada consumidor.
5. **Use `tryFrom` na fronteira** (dado vindo do request, do banco ou de outro sistema) e trate o `null`. Dentro do sistema, trabalhe com o case, não com a string.

Strings continuam aceitáveis só onde a plataforma exige texto: chave de array, coluna SQL, payload do Livewire. Nesses pontos, use `Enum::Case->value`, nunca o literal digitado de novo.

### Exemplo 1: reaproveitar um enum que já existe

Errado: compara o slug do tipo de hardware com um literal, sendo que o sistema já tem `DefaultHardwareTypesEnum`.

```php
if ($manufacturer?->hardware_type?->slug !== 'notebook') {
    return 'unknown';
}
```

Certo: usa o enum padrão do sistema.

```php
use Modules\Inventory\Enums\DefaultHardwareTypesEnum;

if (DefaultHardwareTypesEnum::tryFrom((string) $manufacturer?->hardware_type?->slug) !== DefaultHardwareTypesEnum::Notebook) {
    return FormattingEquipmentGroupEnum::Unknown;
}
```

### Exemplo 2: enum novo derivado de um enum existente, com a lógica de mapeamento dentro dele

Errado: o grupo é uma string e a regra de identificação fica copiada no serviço, na página e na view.

```php
$group = $isApple && $isMacBook ? 'macbook' : ($isNotebook ? 'notebook' : 'unknown');
$systems[$group] ??= '';
```

Certo: o enum concentra os valores e a busca. O case `Notebook` reaproveita o valor do enum padrão.

```php
enum FormattingEquipmentGroupEnum: string
{
    case Notebook = DefaultHardwareTypesEnum::Notebook->value;
    case MacBook = 'macbook';
    case Unknown = 'unknown';

    public static function fromHardware(?string $hardwareTypeSlug, ?string $manufacturerName, ?string $modelName): self
    {
        if (DefaultHardwareTypesEnum::tryFrom((string) $hardwareTypeSlug) !== DefaultHardwareTypesEnum::Notebook) {
            return self::Unknown;
        }

        // ... regra de fabricante e modelo, com early returns
        return self::Notebook;
    }
}

$systems[FormattingEquipmentGroupEnum::Notebook->value] = $data['notebook_operating_system'] ?? '';
```

### Exemplo 3: montar e ler chaves compostas pelo enum

Errado: a chave `"tipo:id"` é montada com concatenação em um lugar e desmontada com `explode` em outro. Basta um erro de digitação em um dos lados para quebrar a seleção sem nenhum aviso.

```php
$key = 'finished:'.$id;

[$kind, $id] = explode(':', $key, 2);
if (! in_array($kind, ['finished', 'reservation'], true)) {
    throw ValidationException::withMessages(['selection' => 'Seleção inválida.']);
}
```

Certo: o enum é o único dono do formato da chave.

```php
enum FormattingQueueItemKindEnum: string
{
    case FinishedProduct = 'finished';
    case Reservation = 'reservation';

    public function key(string $id): string
    {
        return $this->value.':'.$id;
    }

    /** @return array{0: self, 1: string}|null */
    public static function parseKey(string $key): ?array
    {
        [$kind, $id] = array_pad(explode(':', $key, 2), 2, '');
        $case = self::tryFrom($kind);

        if ($case === null || ! Str::isUuid($id)) {
            return null;
        }

        return [$case, $id];
    }
}
```

### Exemplo 4: `match` sobre o enum em vez de `if` com strings, também em Blade

Errado: cada consumidor decide sozinho, com literais, qual campo de estado usar.

```php
$stateKey = $kind === 'finished' ? 'finishedOperatingSystems' : 'reservationOperatingSystems';
```

```blade
@if (($equipmentGroup ?? 'unknown') === 'macbook')
```

Certo: o enum responde, com `match` exaustivo. A view recebe o case, não a string.

```php
public function operatingSystemStateKey(): string
{
    return match ($this) {
        self::FinishedProduct => 'finishedOperatingSystems',
        self::Reservation => 'reservationOperatingSystems',
    };
}
```

```blade
@if ($equipmentGroup === \Modules\Sales\Enums\FormattingEquipmentGroupEnum::MacBook)
```

### Checklist

- [ ] Nenhum valor de domínio novo aparece como literal repetido.
- [ ] Procurei um enum existente antes de criar um novo, e citei qual reaproveitei.
- [ ] A lógica ligada ao valor está no enum, não copiada nos consumidores.
- [ ] Toda conversão de texto externo para enum usa `tryFrom` e trata o `null`.

## 2. Classes enxutas: sem classes gordas

### A regra

Uma página, resource ou componente Filament **coordena a tela**: declara formulário, tabela e actions, chama um serviço e mostra o resultado. Ela não carrega regra de negócio, consulta complexa, validação de domínio nem montagem de HTML em string.

Sinais de classe gorda que obrigam a separar responsabilidades:

- método com mais de uma responsabilidade, ou closure de action com dezenas de linhas;
- regra de negócio (status permitidos, cálculo, decisão de grupo ou tipo) dentro da página;
- a mesma consulta ou validação repetida em dois métodos;
- HTML montado com concatenação de strings dentro do PHP;
- métodos que não são mais chamados depois da mudança (código morto).

Para onde levar cada coisa:

| Responsabilidade | Lugar |
|---|---|
| Regra de negócio, transação, lock, autorização de domínio | Serviço do módulo (`Modules/<Modulo>/app/Services`) |
| Valor de domínio e lógica ligada a ele | Enum |
| Consulta reutilizável | Scope ou método de query no model, ou no serviço |
| Apresentação | Componente nativo do Filament v5; view Blade só com justificativa no SDD |
| Coordenação da tela | Página e action |

Não crie camadas sem uso concreto. Extraia quando houver responsabilidade misturada ou repetição real, não por antecipação.

### Exemplo 1: closure de action enxuta, que delega a um método com nome

Errado: autorização, busca, regra, atualização de tela e notificação dentro da closure.

```php
->action(function (array $record): void {
    Gate::authorize('create', Formatting::class);
    $machine = $record['kind'] === 'finished'
        ? FinishedProduct::query()->where('order_id', $this->record->id)->findOrFail($record['record_id'])
        : SeparationReservations::query()->where('order_id', $this->record->id)->findOrFail($record['record_id']);
    app(FormattingService::class)->startFormatting((string) $machine->id, $machine::class);
    $this->flushCachedTableRecords();
    $this->loadFormattingData();
    Notification::make()->success()->title('Formatação iniciada')->send();
}),
```

Certo: a closure só delega. O método tem um nome que diz o que faz.

```php
->action(fn (array $record) => $this->startTableFormatting($record)),
```

### Exemplo 2: regra de negócio no serviço, não na página

Errado: a página decide em quais status do pedido é permitido concluir.

```php
if (! in_array($this->record->order_status, [SaleStatusEnum::Separating, SaleStatusEnum::Formatting], true)) {
    Notification::make()->danger()->title('Etapa inválida')->send();
    return;
}
$formatting->update(['finished_at' => now(), 'operating_system' => $data['operating_system']]);
```

Certo: o serviço trava o pedido, aplica a regra e grava. A página só chama.

```php
// FormattingService
public function completeFormatting(string $formattingId, ?string $operatingSystem): Formatting
{
    return DB::transaction(function () use ($formattingId, $operatingSystem): Formatting {
        $sale = $this->lockSaleForFormatting($formattingId);
        $this->assertFormattingIsOpen($sale);

        // ... atualização dentro da transação
    });
}

// Página
app(FormattingService::class)->completeFormatting($formattingId, $operatingSystem);
```

### Exemplo 3: um método, uma responsabilidade, sem duplicar validação

Errado: o mesmo método valida, monta o payload, conclui, limpa a seleção e notifica, e ainda repete a validação que o serviço já faz.

```php
public function completeSelected(array $data): void
{
    Validator::make($data, ['ids.*' => ['uuid']])->validate();
    // ... 40 linhas: valida grupos de novo, conclui item a item, limpa a tela, notifica
}
```

Certo: a validação de domínio fica no serviço (um lugar só) e a página separa "executar" de "atualizar a tela".

```php
public function completeSelectedFormatting(array $data): bool
{
    try {
        $count = app(FormattingBatchService::class)->complete($this->record->id, $this->selectedIds(), $this->systemsFrom($data));
    } catch (ValidationException $exception) {
        $this->reportFormattingValidationFailure($exception);

        return false;
    }

    $this->refreshAfterCompletion();
    Notification::make()->success()->title("Formatação concluída para {$count} item(ns)")->send();

    return true;
}
```

### Exemplo 4: nada de HTML montado em string, nada de código morto

Errado: HTML concatenado no PHP, e métodos que ficaram sem chamador depois da mudança mas continuam no arquivo.

```php
$html = '<div class="rounded-lg border px-3 py-3">';
$html .= '<p class="text-sm">'.$info.'</p>';
// ...

public function getSeparatedProductSchema(): Component { /* não é mais usado */ }
```

Certo: componente nativo do Filament (coluna, entry, action) no lugar do HTML. Ao trocar uma tela, apague os métodos, actions e propriedades que perderam o uso, e confirme com Graphify ou busca que não há outro chamador.

```php
TextColumn::make('title')->label('Máquina')->wrap()->limit(160),
TextColumn::make('formatting_status')->label('Situação')->badge(),
```

### Checklist

- [ ] Nenhuma closure de action passa de algumas linhas; o resto foi para método com nome claro.
- [ ] Regra de negócio, transação e lock estão no serviço, não na página.
- [ ] Nenhuma validação de domínio está duplicada entre página e serviço.
- [ ] Não há HTML montado em string; usei componente nativo do Filament v5.
- [ ] Removi o código que perdeu o uso nesta mudança.

## 3. Tratamento de exceções

### A regra

1. **Nunca remova um tratamento de erro existente** sem colocar outro equivalente. Se o código antigo registrava o erro técnico (`ErrorHandler`, `OperationalStageFailure`) e mostrava uma mensagem amigável, o novo também precisa fazer isso.
2. **Em actions e métodos chamados pela tela, trate o erro e retorne.** Mostre a mensagem (erro no campo com `addError` e notificação) e encerre com early return. Não relance a exceção depois de já ter notificado.
3. **Não use `throw` para controlar fluxo dentro do próprio método.** Lançar e capturar na mesma função é um `if` disfarçado: use early return.
4. **`throw` continua certo em dois lugares:**
   - no serviço, para recusar uma operação inválida (`ValidationException`, `AuthorizationException`), porque quem chama decide como mostrar;
   - na fronteira de confiança, para dado adulterado (tipo inválido vindo do request).
5. **Capture o específico antes do genérico.** `ValidationException` vira mensagem para o usuário; `\Throwable` vira registro técnico com mensagem amigável. Nunca engula uma exceção em silêncio.
6. **Para manter um modal aberto depois de uma recusa**, use `$action->halt()`, a API do Filament feita para isso, em vez de relançar a exceção.

### Exemplo 1: não remover o tratamento que já existia

Errado: a refatoração tirou o `try/catch` e a exceção agora sobe crua para a tela.

```php
->action(function (array $record): void {
    $machine = $this->resolveFormattingTableRecord($record);
    app(FormattingService::class)->startFormatting((string) $machine->id, $machine::class);
}),
```

Certo: o erro técnico é registrado e o usuário recebe uma mensagem amigável. O caminho feliz fica depois do `try`.

```php
private function startTableFormatting(array $record): void
{
    try {
        Gate::authorize('create', Formatting::class);
        $machine = $this->resolveFormattingTableRecord($record);
        app(FormattingService::class)->startFormatting((string) $machine->id, $machine::class);
    } catch (\Throwable $exception) {
        $message = OperationalStageFailure::message($exception, 'iniciar formatação', $this->record, 'formatting', 'iniciar a formatação', 'create-formatting');
        Notification::make()->danger()->title('Erro ao iniciar formatação')->body($message)->send();

        return;
    }

    $this->loadFormattingData();
    Notification::make()->success()->title('Formatação iniciada')->send();
}
```

### Exemplo 2: notificar e retornar, sem relançar

Errado: notifica e relança. O usuário recebe o erro duas vezes e o fluxo fica dependente de a exceção ser capturada mais acima.

```php
} catch (ValidationException $exception) {
    Notification::make()->danger()->title('Caixa não excluída')
        ->body(collect($exception->errors())->flatten()->first())->send();

    throw $exception;
}
```

Certo: põe o erro no error bag, notifica e mantém o modal aberto pela API do Filament.

```php
->action(function (SaleBox $record, Action $action): void {
    try {
        app(SaleBoxesService::class)->deleteBox($record->id, $this->record->id);
    } catch (ValidationException $exception) {
        foreach ($exception->errors() as $key => $messages) {
            $this->addError($key, $messages[0]);
        }

        Notification::make()->danger()->title('Caixa não excluída')
            ->body(collect($exception->errors())->flatten()->first())->send();
        $action->halt();
    }

    Notification::make()->success()->title('Caixa excluída')->send();
}),
```

### Exemplo 3: early return no lugar de lançar e capturar na mesma função

Errado: lança só para cair no `catch` logo abaixo.

```php
try {
    if ($formattingId === null) {
        throw ValidationException::withMessages(['formatting' => 'Inicie a formatação antes.']);
    }
    app(FormattingService::class)->updateDetails($formattingId, $key, $notes);
} catch (ValidationException $exception) {
    $this->reportFailure($exception);
    return false;
}
```

Certo: a condição conhecida é tratada direto, com early return. O `try` fica só em volta da chamada que pode falhar de verdade.

```php
if ($formattingId === null) {
    $this->addError('formatting', 'Inicie a formatação antes de registrar a chave de ativação.');

    return false;
}

try {
    app(FormattingService::class)->updateDetails($formattingId, $key, $notes);
} catch (ValidationException $exception) {
    $this->reportFailure($exception);

    return false;
}
```

### Exemplo 4: específico antes do genérico, e `throw` só onde é necessário

Errado: um `catch (\Exception)` genérico engole tudo, inclusive erro de validação que deveria aparecer no campo, e não registra nada.

```php
try {
    app(SaleRollbackService::class)->returnPackingToFormatting($saleId, $userId);
} catch (\Exception $e) {
    // ignora
}
```

Certo: validação vira mensagem, falha inesperada vira registro técnico com mensagem amigável. No serviço, o `throw` recusa a operação inválida.

```php
// Página
try {
    app(SaleRollbackService::class)->returnPackingToFormatting($saleId, $userId);
} catch (ValidationException $exception) {
    Notification::make()->danger()->title('Não foi possível retornar o pedido')
        ->body(collect($exception->errors())->flatten()->first())->send();

    return null;
} catch (\Throwable $exception) {
    ErrorHandler::logTechnicalError($exception, 'retornar pedido para formatação', ['sale_id' => $saleId]);
    Notification::make()->danger()->title('Erro ao retornar para formatação')
        ->body(UserFriendlyErrorEnum::PACKING_ERROR->message())->send();

    return null;
}

// Serviço: aqui o throw é a forma correta de recusar
if ($sale->order_status !== SaleStatusEnum::Packing) {
    throw ValidationException::withMessages([
        'order_status' => 'O pedido não está mais na etapa de Embalagem. Atualize a página.',
    ]);
}
```

### Checklist

- [ ] Nenhum tratamento de erro existente foi removido sem substituto equivalente.
- [ ] Actions e métodos chamados pela tela tratam o erro e retornam; não relançam depois de notificar.
- [ ] Não há `throw` capturado na mesma função; usei early return.
- [ ] `ValidationException` é tratada antes de `\Throwable`, e falhas inesperadas são registradas.
- [ ] `throw` só aparece no serviço, para recusar operação, ou na fronteira de confiança.
