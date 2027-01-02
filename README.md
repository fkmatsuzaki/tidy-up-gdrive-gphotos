# Organizador de Fotos

Reúne fotos e vídeos espalhados em uma pasta nova, separados por data e por tema. Para Windows 10 e 11.

**Seus originais não são movidos, alterados nem apagados.** O programa lê as pastas que você escolher, mostra um plano e só copia depois da sua confirmação.

## Como usar

1. Nesta página, clique em **Code > Download ZIP** e extraia tudo para uma pasta, como `Documentos`.
2. Abra **1_Instalar**. Ele mostra o que falta e pergunta antes de instalar cada item.
3. Abra **2_Organizar**. O assistente aparece no navegador. Deixe a janela preta aberta enquanto usa.

O Windows pode avisar que o arquivo veio da internet, porque o programa não tem assinatura digital. O código está todo na pasta `app` e pode ser lido antes. Baixe só deste repositório.

## As etapas do assistente

| Etapa | O que você faz |
|---|---|
| 1. Pastas | Escolhe o que organizar, o que ignorar e o destino |
| 2. Separação | Define as pastas, os temas prontos e os seus próprios temas |
| 3. Análise | Espera o programa achar repetidos e datas. A tela mostra o ritmo, o tempo que falta e o horário previsto para terminar |
| 4. Revisão | Diz o que fazer com cada foto: copiar, pular ou descartar. Também corrige temas e escolhe os álbuns |
| 5. Cópia | Confirma. Cada arquivo é copiado e conferido |
| 6. Google Drive (opcional, experimental) | Manda para a Lixeira do Drive o que já está, idêntico, no Google Fotos e na pasta nova |

**Os três estados de cada foto:**

- **Copiar:** vai para a pasta nova.
- **Pular:** não é copiada e fica só onde está hoje.
- **Descartar:** não é copiada e entra numa lista do que você pode excluir. O programa não apaga nada; a decisão e a exclusão são suas.

Comece com uma pasta pequena, para conhecer o resultado antes de usar o acervo inteiro.

## Limpar o Google Drive (opcional, experimental)

> **Experimental.** Esta etapa foi testada só com um Google simulado, ainda não com uma conta real. Comece ligando uma pasta pequena do Drive, confira o teste e não esvazie a Lixeira antes de ter certeza de que está tudo no Google Fotos.

Para quem tem as mesmas fotos no Google Drive e no Google Fotos. Não instala nada a mais, mas pede uma **chave do Google criada por você**, de graça: o programa não traz nenhuma, e só você usa a sua.

O programa compara o Drive com o seu Google Takeout, testa com até 10 itens e só continua depois que você confere. Nada é apagado de vez: os itens vão para a Lixeira e podem ser restaurados por 30 dias.

Leia [como criar a chave e usar esta etapa](GOOGLE_DRIVE.md).

## O que é instalado

| Programa | Para que serve | Obrigatório? |
|---|---|---|
| Python | Executa o organizador | Sim |
| Pillow e pillow-heif | Leem as fotos | Sim |
| FFmpeg | Lê a data dos vídeos e mostra miniaturas | Não, mas recomendado |
| Ollama e um modelo Qwen3-VL | IA local que reconhece capturas, memes e documentos | Não |

## De onde vêm as datas

Da pista mais forte para a mais fraca: câmera ou vídeo, Google Takeout, nome do arquivo, nome da pasta. Sem pista, a foto vai para `Sem data`. A data do próprio arquivo só é usada se você marcar essa opção.

## Privacidade e segurança

- As fotos não são enviadas para fora do computador. A IA, se usada, também roda nele.
- A internet é usada pelo instalador e, se você quiser, pela limpeza do Google Drive, que fala direto com o Google. Nenhum conteúdo de foto é enviado nem baixado.
- A sua chave e o acesso ao Google ficam cifrados com a sua conta do Windows.
- As listas e os registros ficam na pasta `OrganizadorDeFotos` do seu usuário. Eles contêm nomes de arquivos e pastas seus: não os compartilhe, nem ao relatar um problema.
- A página do assistente só responde a este computador e ao navegador aberto pelo próprio programa. O endereço tem uma chave que muda a cada uso; não o envie a ninguém.
- As bibliotecas têm versão fixa e SHA-256 conferido na instalação. Os programas vêm do winget, que faz a própria conferência.
- Fotos e vídeos são abertos por uma lista fechada de formatos, para que um arquivo malicioso não acione outros programas.

**O que isso não cobre:** um vírus que já esteja no seu usuário do Windows tem acesso às mesmas fotos que você. Programas que leem imagens e vídeos também podem ter falhas ainda desconhecidas: mantenha-os atualizados e desconfie de arquivos de origem duvidosa.

Achou uma falha de segurança? Use **Security > Report a vulnerability** neste repositório, se a opção estiver disponível. Se não estiver, abra uma issue pedindo um contato, sem descrever a falha em público.

## Limites

- Não envia nem apaga nada no Google Fotos. No Google Drive, só manda itens para a Lixeira, e só na etapa opcional. Para incluir o Google Fotos, peça um Google Takeout, extraia os `.zip` e adicione a pasta na etapa 1.
- Acha arquivos **idênticos**. A mesma foto em tamanhos diferentes conta como duas.
- Arquivos que estão só na nuvem (OneDrive, Google Drive) são pulados.
- A IA erra. Revise as sugestões antes de copiar.
- Se você mudar as regras depois de copiar, o que já foi copiado continua onde está.
- Uma pasta organizada não é um backup. Tenha uma segunda cópia em outro disco.

## Para desinstalar

Se você usou a limpeza do Google Drive, clique antes em **Mais opções > Esquecer a minha chave**.

Apague esta pasta e a pasta `OrganizadorDeFotos` do seu usuário. Python, FFmpeg e Ollama saem pelas Configurações do Windows.

O [GUIA](GUIA.md) explica o método por trás do programa.

## Para quem quiser mexer no código

| Arquivo em `app` | O que faz |
|---|---|
| `nucleo.py` | Inventário, repetidos, datas, temas, plano e cópia |
| `organizador.py` | Servidor local do assistente |
| `pagina.html` | Tela do assistente, sem bibliotecas externas |
| `instalar.ps1` | Instalador; com `-Verificar`, só mostra o que falta |
| `requisitos.txt` | Versões e hashes das bibliotecas |
| `drive.py` | Limpeza opcional do Google Drive (experimental) |
| `testes.py` | Testes com arquivos inventados, em pasta temporária |
| `testes_drive.py` | Testes da limpeza com um Google simulado |

A aparência segue a identidade Recorte dos produtos FKM: leia `app/marca/produtos/guia.md` antes de mudar uma tela.

Depois de instalar, rode os testes na pasta do projeto:

```powershell
app\.venv\Scripts\python.exe app\testes.py
app\.venv\Scripts\python.exe app\testes_drive.py
```

Nunca envie fotos, listas ou bancos de dados reais em um commit. O `.gitignore` já bloqueia os tipos mais comuns.

## Licença

O código usa a licença [Apache 2.0](LICENSE). Você pode usar, modificar e redistribuir, inclusive comercialmente, desde que **mantenha os créditos**:

- inclua a licença e o conteúdo do arquivo [NOTICE](NOTICE);
- mantenha os avisos de autoria e indique os arquivos que você mudou.

Crédito sugerido: *Baseado no [Organizador de Fotos](https://github.com/fkmatsuzaki/tidy-up-gdrive-gphotos), de fkmatsuzaki (FKM).*

O programa é oferecido sem garantia: teste antes com uma pasta pequena e mantenha um backup.

**A marca não está incluída na licença Apache 2.0.** O nome e o bloco FKM, os símbolos, os objetos de papel e a identidade Recorte, em `app/marca/assinatura` e `app/marca/produtos`, são de uso reservado. Se você publicar uma versão modificada, troque-os pelos seus.

As fontes têm licença própria (OFL), em `app/marca/fontes`.
