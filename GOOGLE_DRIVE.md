# Limpar o Google Drive (experimental)

> **Experimental.** Esta etapa foi testada só com um Google simulado, ainda não com uma conta real. Comece ligando uma pasta pequena do Drive, confira o teste e não esvazie a Lixeira antes de ter certeza de que está tudo no Google Fotos.

Etapa opcional do Organizador de Fotos. Manda para a **Lixeira do Google Drive** as fotos e os vídeos que já estão, idênticos, no Google Fotos e na sua pasta organizada. Serve para quem tem o mesmo acervo guardado duas vezes e paga pelo espaço.

Se você não usar esta etapa, nada precisa ser configurado. Não há programa extra para instalar.

## O que entra na lista

Um arquivo só pode sair do Drive se **todas** estas condições valerem:

- o conteúdo é idêntico (mesmo SHA-256) ao de um item do seu Google Takeout, com a ficha `.json` do Google Fotos;
- existe uma cópia feita e conferida por este programa, fora das pastas sincronizadas com o Drive;
- o arquivo é seu e está em Meu Drive, numa pasta que você ligou.

Ficam no Drive: fotos que o Google Fotos comprimiu, versões editadas, itens da lixeira ou da pasta trancada do Google Fotos, fotos de álbuns ou de bibliotecas compartilhadas por outras pessoas, e tudo que não for foto ou vídeo.

## Passo a passo

1. Faça a cópia das fotos (etapa 5).
2. Peça um [Google Takeout](https://takeout.google.com/) só do Google Fotos e baixe todas as partes. Não precisa extrair. Use um pedido recente: ele mostra o Google Fotos do dia em que foi feito.
3. Na etapa **Google Drive**, informe a sua chave, conecte a conta e escolha a pasta do Takeout.
4. Ligue as pastas do Drive que podem ser limpas.
5. Autorize a limpeza e faça o teste com até 10 itens.
6. Abra os links do teste. As fotos devem continuar no Google Fotos. Se puder, espere um dia.
7. Confirme o restante.
8. Em **Mais opções**, encerre o acesso.

O Google apaga de vez o que fica 30 dias na Lixeira. Até lá, **Restaurar tudo no Drive** desfaz a limpeza. O espaço só é liberado quando a Lixeira é esvaziada.

## A sua chave do Google

O programa **não traz nenhuma chave** e os autores não têm acesso à sua conta. Você cria a chave no seu próprio projeto do Google, só você a usa e você responde por ela. Confira as regras e os termos do Google ao criá-la.

### Caminho recomendado: uso pessoal

1. Entre no navegador com a conta do seu Drive e abra a [página de uso pessoal](https://console.cloud.google.com/auth/overview/personal).
2. Crie um projeto.
3. Em tipo de aplicativo, escolha **App para computador** (Desktop app).
4. Leia e aceite os termos, e clique em **Continuar**.
5. Clique em **Fazer download do JSON**. A chave completa só aparece nessa hora.
6. Abra a [API do Google Drive](https://console.cloud.google.com/apis/library/drive.googleapis.com), confira se o projeto é o mesmo e clique em **Ativar**.

Segundo o [Google](https://support.google.com/cloud/answer/15549945), um projeto pessoal só aceita a conta que o criou e não passa por verificação.

### Se o uso pessoal não aparecer

1. Crie um projeto no [Google Cloud](https://console.cloud.google.com/projectcreate) e ative a [API do Google Drive](https://console.cloud.google.com/apis/library/drive.googleapis.com).
2. Abra [Google Auth Platform](https://console.cloud.google.com/auth/overview), clique em começar e preencha o nome e o seu e-mail. Em público, escolha **Externo**.
3. Em **Público-alvo**, adicione o seu e-mail como usuário de teste.
4. Em **Clientes**, crie um cliente do tipo **App para computador** e baixe o JSON.

Nesse caminho, o Google mostra um aviso de app não verificado, que é o projeto que você acabou de criar, e a autorização vence em 7 dias. Se vencer, conecte de novo.

Os nomes dos botões e as regras do Google mudam. Na dúvida, veja a [ajuda oficial](https://support.google.com/cloud/answer/15544987).

## As permissões

| Quando | Permissão | Para quê |
|---|---|---|
| Ao conectar | `drive.metadata.readonly` | Ler nomes, pastas, tamanhos e SHA-256. Não abre os arquivos |
| Ao autorizar a limpeza | `drive` (acesso completo) | Mandar para a Lixeira e restaurar |

O Google não oferece uma permissão menor que alcance arquivos criados por outros programas. O código só usa o acesso completo para mudar o campo "na Lixeira" dos itens da lista; não há nele nenhum comando de exclusão definitiva.

A chave e o acesso ficam em `OrganizadorDeFotos\google.bin`, cifrados com a sua conta do Windows. Depois de escolher a chave, guarde o `.json` baixado em lugar seguro ou apague-o. Não o envie a ninguém.

Para retirar tudo: **Mais opções > Esquecer a minha chave**. Você também pode encerrar o acesso na [sua conta do Google](https://myaccount.google.com/connections) e apagar o projeto no Google Cloud.

## Cuidados

- **Google Drive para computador:** o que vai para a Lixeira do Drive também sai das pastas sincronizadas neste computador. A pasta organizada precisa estar fora delas; o programa confere isso.
- **Deixe a Lixeira cheia por enquanto.** Esvaziá-la acaba com a chance de restaurar.
- **Uma cópia só não é backup.** Antes de limpar, tenha uma segunda cópia em outro disco.
- **Sem garantia.** O programa foi feito para parar na dúvida, mas a decisão e a conta são suas.
