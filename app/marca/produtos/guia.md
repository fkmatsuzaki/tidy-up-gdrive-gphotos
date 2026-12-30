# Recorte: identidade dos produtos FKM

Para sites e aplicativos. Os posts seguem outro manual, que não está neste repositório.

## Arquivos

| Arquivo | Uso |
|---|---|
| `tokens.css` | Cores, temas dia e noite, tipografia, medidas e cortes |
| `aguarde.css` | Animações de espera: símbolo e botão |
| `simbolos/<produto>.svg` | Símbolo âmbar, também para o favicon |
| `simbolos/<produto>-uma-cor.svg` | Letra vazada em uma cor, para carimbo ou nota fiscal |
| `objetos/<objeto>.svg` | Objeto de papel sobre marinho ou céu |
| `objetos/<objeto>-fundo-claro.svg` | O mesmo objeto com contorno, para papel ou branco |

Copie para o projeto esta pasta e `marca/fontes/`. Ajuste os caminhos:

```html
<link rel="stylesheet" href="fontes/fonts.css">
<link rel="stylesheet" href="produtos/tokens.css">
<link rel="stylesheet" href="produtos/aguarde.css">
<link rel="icon" type="image/svg+xml" href="produtos/simbolos/organizador.svg">
```

O tema segue o sistema. Para fixar, use `data-tema="dia"` ou `data-tema="noite"` no `<html>`.

## Doses do recorte

Quanto mais tempo a pessoa passa na tela, menos papel cortado ela vê.

| | Marca | Momento | Trabalho |
|---|---|---|---|
| **Onde** | Site, capa de e-mail, divulgação | Boas-vindas, tela vazia, tarefa concluída | Listas, formulários, ajustes |
| **Cortes** | À vontade, com um objeto de papel | Uma peça só | Só no símbolo |
| **Giro** | Até 4° | Até 2° | Nenhum |
| **Sombra** | 6 a 12 px | 4 a 6 px | 4 px, só no botão principal |
| **Títulos** | Em fita, caixa alta | Sem fita | Sem fita |

A sombra nunca tem desfoque. Os cantos são sempre retos.

## Cor

- **Âmbar:** símbolo e ação principal. Se a tela pede dois botões âmbar, um deles é secundário.
- **Céu:** seleção e apoio, como a aba ativa.
- **Marinho:** marca, menu e avisos. Ponha `data-area="escura"` no bloco para o texto e o foco clarearem.
- **Papel:** fundo de trabalho.
- Âmbar e céu nunca são cor de texto em fundo claro. Para link, use `--fkm-link`.
- Situações levam sempre ícone e texto. A cor só reforça.

## Tipografia

- Montserrat 800 em títulos e 500 a 700 em texto e interface. Caixa alta só nas fitas.
- IBM Plex Mono em valores e códigos.
- Nenhum texto abaixo de 14 px (`--fkm-t-apoio`).

## Botões

```html
<button class="botao principal">Nova cobrança</button>
<button class="botao">Enviar lembrete</button>
```

```css
.botao {
  min-height: var(--fkm-toque);
  padding: 0 20px;
  font: 700 var(--fkm-t-texto)/1.2 var(--fkm-fonte);
  color: var(--fkm-texto);
  background: var(--fkm-folha);
  border: var(--fkm-contorno) solid var(--fkm-borda);
  border-radius: 0;
  cursor: pointer;
}
.botao.principal {
  color: var(--fkm-tinta);
  background: var(--fkm-ambar);
  border-color: var(--fkm-tinta);
  box-shadow: var(--fkm-sombra-botao);
}
.botao.principal:active {
  transform: translate(4px, 4px);
  box-shadow: none;
}
```

## Fita de título

Só na dose Marca. A sombra fica no elemento de fora, porque o corte esconderia a sombra do próprio elemento.

```html
<h1 class="fita"><span>Cobre sem correr atrás</span></h1>
```

```css
.fita {
  width: fit-content;
  margin: 0;
  transform: rotate(-2deg);
  filter: drop-shadow(7px 9px 0 var(--fkm-marinho-fundo));
}
.fita span {
  display: block;
  padding: .2em .42em .24em;
  font: 800 var(--fkm-t-fita)/1.02 var(--fkm-fonte);
  text-transform: uppercase;
  color: var(--fkm-tinta);
  background: var(--fkm-papel);
  clip-path: var(--fkm-corte-fita);
}
```

## Aguarde

O papel troca de corte em quatro quadros, como stop-motion. Sem giro nem transição suave.

**Símbolo:** para abrir o app ou trocar de tela. A letra é o segundo `<path>` do arquivo em `simbolos/`.

```html
<div class="aguarde" role="status">
  <div class="aguarde-simbolo" aria-hidden="true">
    <span class="aguarde-papel"></span>
    <svg viewBox="0 0 40 40"><path fill="#14202B" fill-rule="evenodd" d="M14,8L26.5,8.5L33,15L32.5,26L26,32L13.5,31.5L7,25L7.5,14.5ZM17,15L14.5,17.5L14.5,22.5L17,25L23,25L25.5,22.5L25.5,17.5L23,15Z"/></svg>
  </div>
  Abrindo suas cobranças…
</div>
```

**Botão:** para enviar ou salvar. Usa as classes da seção [Botões](#botões).

```html
<button class="botao principal enviando" aria-disabled="true">
  <span class="aguarde-papel" aria-hidden="true"></span>Enviando…
</button>
```

- O texto diz o que está acontecendo: "Enviando…", "Salvando…", "Abrindo suas cobranças…".
- O símbolo só aparece depois de meio segundo, para não piscar em esperas curtas.
- `aria-disabled` avisa o leitor de tela, mas não trava o botão. Ignore novos cliques no código até a resposta chegar.
- Com "menos movimento" ligado no sistema, o papel fica parado e o texto continua.
- Se der erro, troque a espera por uma mensagem que diga o que fazer.

## Produto novo

1. Desenhe a inicial só com linhas retas, em uma grade de 40 × 40, sobre um bloco âmbar com corte próprio.
2. Confira o símbolo a 20 px. A letra precisa continuar legível.
3. Escolha um objeto de papel que explique o produto. Faça as versões para fundo escuro e claro.
4. Escreva o nome em Montserrat 800, ao lado do símbolo.
5. Assine com o bloco FKM ([fkm.svg](../assinatura/fkm.svg)) no rodapé.

## Antes de lançar

- Navegar só com o teclado e ver o foco em todas as telas.
- Conferir contraste nos temas dia e noite: 4,5:1 para texto e 3:1 para contornos de campo.
- Abrir em 390 px. Tabelas viram listas, sem rolagem lateral.
- Erros dizem o que falta e como corrigir.
