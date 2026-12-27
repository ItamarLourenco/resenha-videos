# Regras dos vídeos

Valem para todos: times, Giro do Mundo, Fofocas, Bolsa, Novelas e os próximos.
Pedido novo do dono entra aqui, é aplicado nos prompts e no código, e já sobe para os próximos vídeos.

## 1. Formato
1. Reels com 1:15 (75 segundos).
2. Story com no máximo 60 segundos, limite do Instagram: sai a notícia menos importante, nunca a primeira.
3. Sem legendas na tela.
4. Três arquivos por vídeo: reels (9:16), feed (4:5) e story (9:16), mais o texto do post.
5. Nada cortado nem grudado na borda: tudo dentro da área que o feed mostra.
6. Nunca um texto ou número em cima do outro.

## 2. Visual
7. Fonte Barlow em todos.
8. Capa com a data bem grande e os assuntos do dia. Nos times, também os últimos jogos.
9. Logo da Resenha no topo de cada cena.
   Notícias, Fofocas, Bolsa e Novelas (e a Resenha Brasil): de manhã, fundo claro com letras escuras; à noite, fundo escuro. Sem sol, lua nem estrelas
   (`src/Day.tsx`, sozinho, pela edição). A capa e a voz dizem se é a edição da manhã ou da noite. Os vídeos dos times não têm isso.
10. Todo time aparece com o escudo. Se faltar, procurar antes de gerar o vídeo.
11. O máximo de imagem que der: toda parte do vídeo com foto, e se a certa não existir, uma do lugar, do assunto ou de outra pessoa da história.
    Fotos só de uso livre, com o crédito na tela, e que não enganem.
12. Título curto (até 30 letras), com o nome ou o fato. Nunca genérico, como "Mercado da bola".

## 3. Texto e voz
13. Abertura, 5 ou 6 notícias da mais para a menos importante, e no fim "siga a gente no Insta".
14. Frases completas e naturais, sem pausa longa.
15. O que aparece na tela é o mesmo que a voz está dizendo.
    Voz animada em todos os vídeos, com energia e ritmo rápido, narrada pelo Google AI Studio (Gemini). Só notícia com mortos ou feridos é séria.
16. Não inventar nada: todo número precisa estar na notícia, e uma segunda leitura confere o roteiro.
17. O que não é certo leva "teria" ou "segundo a imprensa".
18. Nada de aposta, palavrão ou detalhe chocante.
    Nos times, jogo entre rivais é "clássico", nunca "Dérbi".

## 4. Cada tipo
19. **Times:** sempre todos os campeonatos que o time joga, com os próximos jogos. Tom de torcedor bem informado.
20. **Giro do Mundo:** neutro, sem tomar lado, com as fontes na tela. No máximo uma notícia de guerra e uma de tragédia por edição; o resto varia, sem mortes
    (economia, ciência, saúde, tecnologia, natureza, cultura). A última notícia é leve.
21. **Fofocas:** só o que a pessoa contou ou mostrou em público, com as fontes na tela. Fora: boato, traição, doença, morte, corpo, sexualidade, crime, política, religião e criança. Sem deboche.
22. **Bolsa:** às 7h, notícias da economia e os mercados lá fora; às 19h, o fechamento do pregão (sem pregão, mais notícias). Variação oficial
    das ações e dólar do fechamento publicado pela imprensa. Motivo só se uma manchete disser. Nunca recomendar nem prever preço, com o aviso
    "não é recomendação de investimento" na tela.
23. **Novelas:** às 7h, os capítulos de ontem, sem spoiler (sem capítulo ontem, bastidores); às 19h, bastidores e, com alerta, um gostinho de
    hoje à noite. Fotos livres dos atores, nunca imagens das emissoras; sem foto, o nome da personagem. Aviso "página de fãs" na tela.
24. **Curiosidades dos times:** uma história por vídeo, conferida antes. A capa é diferente do resumo do dia: fundo na segunda cor da camisa do time,
    selo "CURIOSIDADE" com o número, e o título grande no lugar da data. Sai todo dia às 19h, um tema por
    dia, da fila em `online/curiosidades.json`; acabou a fila, o Claude escolhe um tema novo. Fatos só da Wikipédia, conferidos numa segunda leitura.
    Fotos livres, com crédito; sem foto na capa, a camisa desenhada (nunca a real). Escudo dos clubes no placar.

## 5. Publicação
25. Os 6 times saem sozinhos 2 vezes por dia: o resumo, por volta das 7h20, e a curiosidade, às 19h. Reels, feed e story.
26. Giro do Mundo, Fofocas, Bolsa e Novelas têm 2 edições por dia, às 7h e às 19h, e uma nunca repete a outra. Notícia que continua só volta com
    fato novo, e não nas 2 edições seguintes. É postado o que já tem conta ligada.
27. Não repostar: mudança vale só para os vídeos novos.
28. Formato novo é mostrado primeiro e só é publicado depois do ok.
29. Se o roteiro não passar na conferência, não tem vídeo naquela edição. Melhor não postar do que postar errado.
    YouTube: o mesmo vídeo do Instagram, na mesma hora, como Short, no canal de cada conta que já tem um (`online/youtube.py`).
