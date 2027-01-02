# Como organizar um acervo pessoal de fotos e vídeos

Guia genérico, baseado em um projeto real com dezenas de milhares de arquivos espalhados entre HDs, celulares antigos, Google Drive e Google Fotos. Serve como roteiro para outros acervos.

## O problema

Depois de alguns anos, é comum ter:

- a mesma foto em vários lugares: HD, backup do celular, nuvem;
- versões diferentes da mesma foto: original, comprimida, editada;
- pastas com nomes que não ajudam, como `backup antigo` ou `celular 2`;
- fotos sem data, ou com a data da cópia no lugar da data da foto;
- lembranças misturadas com memes, capturas de tela e arquivos de WhatsApp.

## O objetivo

1. Reunir tudo em **uma pasta principal**, organizada por data e álbum.
2. Identificar repetidos **sem perder nada**.
3. Recuperar as datas que faltam.
4. Separar o acervo (lembranças) do resto (memes, capturas, mensagens).
5. Manter na nuvem uma cópia só do acervo, em boa qualidade.

## Os princípios

Valem mais do que qualquer ferramenta.

- **Preservar é mais importante que economizar espaço.** Na dúvida, fica.
- **Simular antes de executar.** Cada etapa gera primeiro uma lista do que seria feito. Só depois de revisada ela é executada.
- **Nunca alterar os originais.** Correções, como gravar uma data, são feitas em cópias.
- **Copiar, conferir e só então pensar em apagar.** Cópia e descarte são etapas separadas, cada uma com sua aprovação.
- **A decisão é da pessoa.** Programas e IA sugerem, mas nunca substituem uma escolha já feita.
- **Tudo pode ser retomado ou desfeito.** Cada etapa registra o que fez.
- **Privacidade por padrão.** A análise das imagens é feita no próprio computador.

## Ferramentas utilizadas

| Ferramenta | Para que serve |
|---|---|
| Python e Pillow | Scripts de análise, cópia e leitura de imagens |
| ffmpeg / ffprobe | Ler datas e dados de vídeos e formatos como HEIC |
| SQLite | Guardar o progresso, para retomar de onde parou |
| CSV | Listas e planos que podem ser abertos no Excel e revisados |
| rclone | Listar o que está no Google Drive |
| Google Takeout | Baixar tudo o que está no Google Fotos, com datas e álbuns |
| Ollama com Qwen3-VL | IA que roda no computador e reconhece o tipo de cada imagem |
| Páginas web locais | Revisar fotos em lote, clicando nas miniaturas |
| Assistente de IA para código | Escrever os scripts, conferir resultados e documentar |

### Alguns conceitos

- **SHA-256:** a "impressão digital" do arquivo. Se dois arquivos têm o mesmo valor, o conteúdo é idêntico, mesmo com nomes diferentes.
- **EXIF:** dados que a câmera grava dentro da foto, como data e modelo do aparelho.
- **dHash:** assinatura visual. Ajuda a achar a mesma foto em tamanhos diferentes, mas é só um indício, não uma prova.

## O passo a passo

### 1. Fazer o inventário
Liste todos os arquivos, sem mover nada: caminho, tamanho, tipo e data. Faça o mesmo com a nuvem. Cuidado com atalhos e pastas espelhadas, que fazem o mesmo arquivo ser contado duas vezes.

### 2. Encontrar os repetidos
Calcule o SHA-256 e agrupe os arquivos idênticos. Para ganhar tempo, calcule só para arquivos com o mesmo tamanho de outro. A partir daqui, decida por **grupo**, e não por arquivo.

Uma foto pode estar repetida de propósito, em um álbum ou projeto. Registre isso antes de descartar uma cópia.

### 3. Recuperar as datas
Use as pistas da mais forte para a mais fraca:

1. data da câmera (EXIF) ou de criação do vídeo;
2. data no nome do arquivo;
3. fotos vizinhas na mesma sequência de nomes;
4. nome da pasta;
5. data de modificação do arquivo, a menos confiável.

Anote sempre de onde veio a data e se ela é exata ou estimada. Sem pista boa, a foto vai para uma pasta "sem data".

### 4. Simular a nova organização
Defina as pastas e gere uma lista com origem e destino de cada arquivo. Um modelo simples:

```text
Fotos e Vídeos/
  00_A_Organizar/       mensagens, capturas, memes
  01_Acervo/
    2015/
      07/
      Nome do álbum/
  02_Sem_Data_Identificada/
```

Dê um número de versão a cada simulação e nunca sobrescreva a anterior.

### 5. Revisar o que o programa não sabe decidir
Mostre as fotos em uma página, em grupos, com botões para decidir várias de uma vez e desfazer. Revise só os casos duvidosos: olhar tudo não é viável.

### 6. Testar com uma amostra e copiar
Copie algumas centenas de arquivos para uma pasta de teste e confira. Depois faça a cópia completa, que deve:

- recusar-se a sobrescrever;
- conferir o SHA-256 de cada arquivo;
- retomar de onde parou.

### 7. Comparar com o Google Fotos
Peça um Google Takeout e indexe os arquivos `.zip` sem extrair. A comparação mostra:

- o que já está nos dois lugares;
- o que só existe na nuvem e precisa ser baixado;
- o que falta enviar;
- o que está na nuvem em versão menor que a sua.

### 8. Preparar uma pasta de envio
Crie uma pasta temporária só com cópias do que falta enviar. Grave nessas cópias as datas recuperadas. Nunca aponte o backup para o acervo inteiro.

### 9. Fazer a triagem com IA local
Antes de enviar, procure memes, capturas e documentos:

1. Separe as fotos com modelo de câmera no EXIF. Quase todas são fotos de verdade.
2. Passe o restante pela IA local, começando por uma amostra.
3. Revise as suspeitas em uma página e marque o que sai.

A IA é boa em reconhecer capturas e memes. Ela não sabe quais fotos importam para você.

### 10. Enviar e conferir
Teste com poucas dezenas de arquivos variados: foto, vídeo, PNG, com e sem data corrigida. Confira data, resolução e qualidade no site. Só então envie o resto.

### 11. Limpar a nuvem, por último
Depois de confirmar que tudo chegou, de preferência com um novo Takeout, avalie remover versões menores, memes e mensagens. Antes de apagar, verifique:

- se há cópia no seu computador;
- se o item guarda uma edição que só existe na nuvem;
- se apagar na nuvem também apaga no celular.

### 12. Manter
- Repita o inventário e a comparação de tempos em tempos.
- Tenha uma segunda cópia em outro HD. **Uma pasta organizada não é um backup.**

## O programa que acompanha este guia

O Organizador de Fotos cobre as etapas 1 a 6 e a triagem com IA da etapa 9, com um assistente que mostra o plano antes de copiar. Veja o [README](README.md).

Da etapa 11, ele cobre só a [limpeza do Google Drive](GOOGLE_DRIVE.md), que é opcional e ainda experimental. O resto do Google Fotos (7, 8 e 10) continua manual: o programa não envia nem apaga nada lá.

| Arquivo em `app` | Propósito |
|---|---|
| `instalar.ps1` | Confere o que falta e pergunta antes de instalar |
| `organizador.py` e `pagina.html` | O assistente que abre no navegador |
| `nucleo.py` | Inventário, repetidos, datas, temas, plano e cópia |
| `drive.py` | Limpeza opcional do Google Drive (experimental) |
| `testes.py` e `testes_drive.py` | Testes automáticos, com arquivos inventados |

## O que aprendemos

- **Data da pasta engana.** Muitos programas criam pastas com o dia da importação, e não o da foto.
- **Vídeos costumam guardar o horário em UTC.** Converta para o fuso local, ou vídeos feitos à noite podem cair no dia seguinte.
- **A extensão pode mentir.** Há vídeos com nome `.jpg` e fotos com nome `.mov`. Olhe o conteúdo.
- **Mesmo nome não é mesma foto.** Câmeras reiniciam a numeração.
- **Fotos de verdade se escondem no WhatsApp.** Não apague essa pasta inteira.
- **O Google Fotos pode ignorar, sem avisar, um arquivo que já recebeu antes**, mesmo que só guarde a versão comprimida. Nos nossos testes, uma pequena mudança no arquivo, fora da imagem, resolveu.
- **O envio pelo site é limitado pelo ritmo do próprio site**, mais do que pela internet. Reserve de horas a dias.
- **As regras dos serviços mudam.** Confira a ajuda oficial antes de cada envio.
- **Teste pequeno evita problema grande.** Quase todos os erros apareceram nas amostras.

## Como pedir ajuda a um assistente de IA

1. Escreva as regras em um arquivo que ele leia sempre, como `AGENTS.md`: o que é proibido, quais são os originais e quais pastas são destino.
2. Peça primeiro só o inventário e um diagnóstico.
3. Exija simulação e aprovação separada para copiar, mover, enviar e apagar.
4. Peça que ele mostre números e conferências, e não só "pronto".
5. Peça que ele trabalhe com contagens e scripts locais, sem abrir suas fotos, se você não quiser enviá-las a um serviço externo.
6. Mantenha um arquivo com o estado atual, para continuar em outro dia.

## Checklist

- [ ] Inventário do computador e da nuvem
- [ ] Repetidos agrupados por SHA-256
- [ ] Datas recuperadas, com a origem anotada
- [ ] Simulação gerada e revisada
- [ ] Cópia de teste conferida
- [ ] Cópia completa conferida
- [ ] Comparação com o Google Fotos
- [ ] Pasta de envio montada e triada
- [ ] Teste de envio conferido
- [ ] Envio completo conferido
- [ ] Limpeza da nuvem aprovada, item por item ou por grupo
- [ ] Segunda cópia em outro HD
