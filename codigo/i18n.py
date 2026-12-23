from __future__ import annotations

import re

LANGUAGES = (("es", "Español", "the creator's language"), ("en", "English", ""),
             ("pt", "Português", ""), ("fr", "Français", ""))
_ORDER = ("en", "pt", "fr")
_current = "es"


def set_language(code: str) -> None:
    global _current
    _current = code if code in {c for c, _n, _x in LANGUAGES} else "es"


def language() -> str:
    return _current


def name() -> str:
    return next(n for c, n, _x in LANGUAGES if c == _current)


def tr(text: str) -> str:
    if _current == "es" or not text:
        return text
    i = _ORDER.index(_current)
    if text in TEXTS:
        return TEXTS[text][i]
    numbers = re.findall(r"\d+", text)
    pattern = re.sub(r"\d+", "#", text)
    if pattern not in TEXTS:
        return _tr_parts(text, i)
    values = iter(numbers)
    return re.sub("#", lambda _m: next(values), TEXTS[pattern][i])


TEXTS: dict[str, tuple[str, str, str]] = {
    "Launcher FNaF (no oficial, hecho por fans)": (
        "FNaF Launcher (unofficial, fan-made)", "Launcher FNaF (não oficial, feito por fãs)",
        "Launcher FNaF (non officiel, créé par des fans)"),
    "Proyecto no oficial hecho por fans. Sin relación con Scott Cawthon ni Steel Wool.": (
        "Unofficial fan project. Not affiliated with Scott Cawthon or Steel Wool.",
        "Projeto não oficial feito por fãs. Sem relação com Scott Cawthon nem Steel Wool.",
        "Projet de fans non officiel. Sans lien avec Scott Cawthon ni Steel Wool."),
    "Juegos": ("Games", "Jogos", "Jeux"),
    "Libros": ("Books", "Livros", "Livres"),
    "Launcher FNaF": ("FNaF Launcher", "Launcher FNaF", "Launcher FNaF"),
    "Fan-Games": ("Fan-Games", "Fan-Games", "Fan-Games"),
    "Música: sí": ("Music: on", "Música: sim", "Musique : oui"),
    "Música: no": ("Music: off", "Música: não", "Musique : non"),
    "Música: sin archivo": ("Music: no file", "Música: sem arquivo", "Musique : aucun fichier"),
    "Música: aún no": ("Music: not yet", "Música: ainda não", "Musique : pas encore"),
    "Aún no tenemos el audio de este juego": ("We don't have this game's audio yet", "Ainda não temos o áudio deste jogo",
                                              "Nous n'avons pas encore l'audio de ce jeu"),
    "Editar partida": ("Edit save", "Editar save", "Modifier la partie"),
    "Trainer": ("Trainer", "Trainer", "Trainer"),
    "Cerrar trainer": ("Close trainer", "Fechar trainer", "Fermer le trainer"),
    "Idioma": ("Language", "Idioma", "Langue"),
    "Cargando idioma…": ("Loading language…", "Carregando idioma…", "Chargement de la langue…"),
    "Rueda del ratón o flechas izquierda / derecha para cambiar de juego": (
        "Mouse wheel or left / right arrows to switch games",
        "Roda do mouse ou setas esquerda / direita para trocar de jogo",
        "Molette ou flèches gauche / droite pour changer de jeu"),
    "No se pudo leer games.json (falta o es inválido).": (
        "Couldn't read games.json (missing or invalid).", "Não foi possível ler games.json (ausente ou inválido).",
        "Impossible de lire games.json (absent ou invalide)."),
    "Próximamente": ("Coming soon", "Em breve", "Bientôt"),
    "Detectar\nde nuevo": ("Detect\nagain", "Detectar\nde novo", "Détecter\nà nouveau"),
    "Localizar\njuego": ("Locate\ngame", "Localizar\njogo", "Localiser\nle jeu"),
    "Ver en\nla wiki": ("See on\nthe wiki", "Ver na\nwiki", "Voir sur\nle wiki"),
    "Elegir mi\ncopia": ("Choose my\ncopy", "Escolher\nminha cópia", "Choisir ma\ncopie"),
    "Portada nueva": ("New cover", "Capa nova", "Nouvelle"),
    "Portada vieja": ("Old cover", "Capa antiga", "Ancienne"),
    "Ver novela gráfica": ("See graphic novel", "Ver graphic novel", "Voir la BD"),
    "Ver la novela": ("See the novel", "Ver o romance", "Voir le roman"),
    "Detectando…": ("Detecting…", "Detectando…", "Détection…"),
    "Leer": ("Read", "Ler", "Lire"),
    "Buscar\nel libro": ("Find the\nbook", "Procurar\no livro", "Chercher\nle livre"),
    "Jugar": ("Play", "Jogar", "Jouer"),
    "Obtener gratis\nen {}": ("Get it free\non {}", "Baixar grátis\nno {}", "Gratuit sur\n{}"),
    "Ver en {}": ("View on {}", "Ver no {}", "Voir sur {}"),
    "Instalado": ("Installed", "Instalado", "Installé"),
    "Tu copia: {}": ("Your copy: {}", "Sua cópia: {}", "Ta copie : {}"),
    "Ruta manual: {}": ("Manual path: {}", "Caminho manual: {}", "Chemin manuel : {}"),
    "Juego fuera de Steam. Descárgalo y pulsa Localizar juego.": (
        "Not on Steam. Download it and press Locate game.", "Fora da Steam. Baixe e clique em Localizar jogo.",
        "Hors Steam. Télécharge-le et clique sur Localiser le jeu."),
    " (la ruta guardada ya no existe y se olvidó)": (
        " (the saved path no longer exists and was forgotten)", " (o caminho salvo não existe mais e foi esquecido)",
        " (le chemin enregistré n'existe plus et a été oublié)"),
    "No se pudo abrir. ¿Está Steam/el navegador disponible?": (
        "Couldn't open it. Is Steam / your browser available?", "Não abriu. A Steam / o navegador está disponível?",
        "Impossible d'ouvrir. Steam / le navigateur est disponible ?"),
    "No se pudo abrir el archivo.": ("Couldn't open the file.", "Não foi possível abrir o arquivo.",
                                     "Impossible d'ouvrir le fichier."),
    "El archivo elegido no existe.": ("The chosen file doesn't exist.", "O arquivo escolhido não existe.",
                                      "Le fichier choisi n'existe pas."),
    "Selecciona tu copia de {}": ("Select your copy of {}", "Selecione sua cópia de {}", "Choisis ta copie de {}"),
    "Selecciona el .exe de {}": ("Select the .exe of {}", "Selecione o .exe de {}", "Choisis le .exe de {}"),
    "Libro (PDF o EPUB)": ("Book (PDF or EPUB)", "Livro (PDF ou EPUB)", "Livre (PDF ou EPUB)"),
    "Ejecutable": ("Executable", "Executável", "Exécutable"),
    "Todos": ("All files", "Todos", "Tous"),
    "Steam no está instalado o no se encontró.": (
        "Steam isn't installed or wasn't found.", "A Steam não está instalada ou não foi encontrada.",
        "Steam n'est pas installé ou introuvable."),
    "El juego no está instalado en Steam.": (
        "The game isn't installed on Steam.", "O jogo não está instalado na Steam.",
        "Le jeu n'est pas installé sur Steam."),
    "Aún no sale: previsto para junio de #": (
        "Not out yet: expected June #", "Ainda não saiu: previsto para junho de #",
        "Pas encore sorti : prévu en juin #"),
    "Colección de novelas gráficas, volumen #": (
        "Graphic novel collection, volume #", "Coleção de graphic novels, volume #",
        "Collection de BD, volume #"),
    "Cómo se hicieron las películas": ("The making of the movies", "Como os filmes foram feitos",
                                       "Les coulisses des films"),
    "El FNaF # rehecho, con modo historia y retos extra. Por Taaryn.": (
        "FNaF # remade, with a story mode and extra challenges. By Taaryn.",
        "FNaF # refeito, com modo história e desafios extras. Por Taaryn.",
        "FNaF # refait, avec un mode histoire et des défis en plus. Par Taaryn."),
    "El tercero de la saga de Candy, por Emil Macko.": (
        "The third Candy's game, by Emil Macko.", "O terceiro jogo da saga Candy, por Emil Macko.",
        "Le troisième jeu de la saga Candy, par Emil Macko."),
    "La versión rehecha del primero, por Emil Macko.": (
        "The remake of the first game, by Emil Macko.", "A versão refeita do primeiro, por Emil Macko.",
        "La version refaite du premier, par Emil Macko."),
    "Terror en #D recorriendo una atracción. Por PowerLine Studios.": (
        "#D horror walking through an attraction. By PowerLine Studios.",
        "Terror em #D percorrendo uma atração. Por PowerLine Studios.",
        "Horreur en #D dans une attraction. Par PowerLine Studios."),
    "Fazbear Frights, libro #": ("Fazbear Frights, book #", "Fazbear Frights, livro #", "Fazbear Frights, livre #"),
    "Tales from the Pizzaplex, libro #": (
        "Tales from the Pizzaplex, book #", "Tales from the Pizzaplex, livro #", "Tales from the Pizzaplex, livre #"),
    "Guía oficial · #": ("Official guide · #", "Guia oficial · #", "Guide officiel · #"),
    "La película en novela": ("The movie novel", "O filme em romance", "Le roman du film"),
    "La segunda película en novela": ("The second movie novel", "O segundo filme em romance",
                                      "Le roman du deuxième film"),
    "Libro extra: archivos de Fazbear Entertainment": (
        "Extra book: Fazbear Entertainment files", "Livro extra: arquivos da Fazbear Entertainment",
        "Livre bonus : les dossiers de Fazbear Entertainment"),
    "Libro extra: el diario del guardia, con secretos": (
        "Extra book: the guard's logbook, with secrets", "Livro extra: o diário do guarda, com segredos",
        "Livre bonus : le journal du gardien, avec des secrets"),
    "Libro extra: fichas de los personajes": (
        "Extra book: character profiles", "Livro extra: fichas dos personagens",
        "Livre bonus : fiches des personnages"),
    "Libro extra: fichas, edición ampliada": (
        "Extra book: profiles, expanded edition", "Livro extra: fichas, edição ampliada",
        "Livre bonus : fiches, édition augmentée"),
    "Libro extra: guía de Security Breach": (
        "Extra book: Security Breach guide", "Livro extra: guia de Security Breach",
        "Livre bonus : guide de Security Breach"),
    "Libro extra: guía de Security Breach actualizada": (
        "Extra book: updated Security Breach guide", "Livro extra: guia atualizado de Security Breach",
        "Livre bonus : guide de Security Breach mis à jour"),
    "Libro extra: guía de los juegos": ("Extra book: guide to the games", "Livro extra: guia dos jogos",
                                        "Livre bonus : guide des jeux"),
    "Libro extra: guía oficial actualizada": (
        "Extra book: updated official guide", "Livro extra: guia oficial atualizado",
        "Livre bonus : guide officiel mis à jour"),
    "Libro extra: guía renovada · #": ("Extra book: revised guide · #", "Livro extra: guia renovado · #",
                                       "Livre bonus : guide revu · #"),
    "Novela gráfica # de #": ("Graphic novel # of #", "Graphic novel # de #", "BD # sur #"),
    "Novela interactiva #: tú eliges": (
        "Interactive novel #: you choose", "Romance interativo #: você escolhe", "Roman interactif # : à toi de choisir"),
    "Pizzaplex en novela gráfica, volumen #": (
        "Pizzaplex graphic novel, volume #", "Pizzaplex em graphic novel, volume #", "Pizzaplex en BD, volume #"),
    "Recetas de FNaF": ("FNaF recipes", "Receitas de FNaF", "Recettes FNaF"),
    "Recetas de postres": ("Dessert recipes", "Receitas de sobremesas", "Recettes de desserts"),
    "Trilogía de novelas, # · #": ("Novel trilogy, # · #", "Trilogia de romances, # · #", "Trilogie de romans, # · #"),
    "Noche": (
        "Night", "Noite", "Nuit"),
    "Radar": (
        "Radar", "Radar", "Radar"),
    "Historia": (
        "Story", "História", "Histoire"),
    "Extras": (
        "Extras", "Extras", "Extras"),
    "Preparar noche": (
        "Set up night", "Preparar noite", "Préparer la nuit"),
    "Trucos": (
        "Cheats", "Truques", "Triches"),
    "Sustos": (
        "Jumpscares", "Sustos", "Jumpscares"),
    "Finales": (
        "Endings", "Finais", "Fins"),
    "Cinemáticas": (
        "Cutscenes", "Cinemáticas", "Cinématiques"),
    "Secretos": (
        "Secrets", "Segredos", "Secrets"),
    "Minijuegos": (
        "Minigames", "Minijogos", "Mini-jeux"),
    "Dinero": (
        "Money", "Dinheiro", "Argent"),
    "Ir a": (
        "Go to", "Ir para", "Aller à"),
    "Sonidos": (
        "Sounds", "Sons", "Sons"),
    "Terminar noche": (
        "End night", "Terminar noite", "Finir la nuit"),
    "¿Seguro? Avanza": (
        "Sure? It advances", "Certeza? Avança", "Sûr ? Ça avance"),
    "Guardar logros: sí": (
        "Save unlocks: yes", "Salvar conquistas: sim", "Garder les succès : oui"),
    "Guardar logros: no": (
        "Save unlocks: no", "Salvar conquistas: não", "Garder les succès : non"),
    "< Back": (
        "< Back", "< Voltar", "< Retour"),
    "Úsalo en la tienda.": (
        "Use it in the shop.", "Use na loja.", "À utiliser dans la boutique."),
    "¿Quién sale?": (
        "Who shows up?", "Quem aparece?", "Qui sort ?"),
    "Jugar esta noche >": (
        "Play this night >", "Jogar esta noite >", "Jouer cette nuit >"),
    "¿Seguro? Cambia tu día": (
        "Sure? Changes your day", "Certeza? Muda seu dia", "Sûr ? Change ton jour"),
    "Fijar en mi partida": (
        "Set in my save", "Fixar no meu save", "Fixer dans ma partie"),
    "Sin calor": (
        "No heat", "Sem calor", "Sans chaleur"),
    "Sin anuncios": (
        "No ads", "Sem anúncios", "Sans pubs"),
    "Congelarlos": (
        "Freeze them", "Congelar todos", "Les figer"),
    "Solo dentro de una noche.": (
        "Only during a night.", "Só durante uma noite.", "Seulement pendant une nuit."),
    "Pulsa una cara.": (
        "Click a face.", "Clique em um rosto.", "Clique sur un visage."),
    "Cuenta como morir.": (
        "It counts as dying.", "Conta como morrer.", "Ça compte comme une mort."),
    "Entra en una noche.": (
        "Start a night.", "Entre em uma noite.", "Lance une nuit."),
    "sala #": (
        "room #", "sala #", "salle #"),
    "conducto izq.": (
        "left vent", "duto esq.", "conduit gauche"),
    "conducto der.": (
        "right vent", "duto dir.", "conduit droit"),
    "¡REJILLA IZQ.!": (
        "LEFT GRATE!", "GRADE ESQ.!", "GRILLE GAUCHE !"),
    "¡REJILLA DER.!": (
        "RIGHT GRATE!", "GRADE DIR.!", "GRILLE DROITE !"),
    "¡ENCIMA DE TI!": (
        "ON TOP OF YOU!", "EM CIMA DE VOCÊ!", "SUR TOI !"),
    "El incendio": (
        "The fire", "O incêndio", "L'incendie"),
    "Final malo": (
        "Bad ending", "Final ruim", "Mauvaise fin"),
    "Intro de Baby": (
        "Baby's intro", "Intro da Baby", "Intro de Baby"),
    "Intro retro": (
        "Retro intro", "Intro retrô", "Intro rétro"),
    "Tarjeta tutorial": (
        "Tutorial card", "Cartão tutorial", "Carte tutoriel"),
    "Primer día": (
        "First day", "Primeiro dia", "Premier jour"),
    "Créditos": (
        "Credits", "Créditos", "Crédits"),
    "Patitos": (
        "Duck pond", "Patinhos", "Canards"),
    "Barril de globos": (
        "Balloon barrel", "Barril de balões", "Tonneau à ballons"),
    "Aros": (
        "Hoops", "Argolas", "Anneaux"),
    "Torre de pelotas": (
        "Ball tower", "Torre de bolas", "Tour de balles"),
    "Carrito de globos": (
        "Balloon cart", "Carrinho de balões", "Chariot à ballons"),
    "Limonada": (
        "Lemonade", "Limonada", "Limonade"),
    "Ponche de frutas": (
        "Fruit punch", "Ponche de frutas", "Punch aux fruits"),
    "La casa (noche)": (
        "The house (night)", "A casa (noite)", "La maison (nuit)"),
    "Fruity Maze nivel #": (
        "Fruity Maze level #", "Fruity Maze nível #", "Fruity Maze niveau #"),
    "Marioneta #": (
        "Puppet #", "Marionete #", "Marionnette #"),
    "Pantalla oculta #": (
        "Hidden screen #", "Tela oculta #", "Écran caché #"),
    "Candy: historia #": (
        "Candy: story #", "Candy: história #", "Candy : histoire #"),
    "Ponche raro": (
        "Weird punch", "Ponche estranho", "Punch bizarre"),
    "Título": (
        "Title", "Título", "Titre"),
    "Tienda": (
        "Shop", "Loja", "Boutique"),
    "Blueprint": (
        "Blueprint", "Blueprint", "Plan"),
    "Activado.": (
        "On.", "Ativado.", "Activé."),
    "Desactivado.": (
        "Off.", "Desativado.", "Désactivé."),
    "Susto": (
        "Jumpscare", "Susto", "Jumpscare"),
    "Abriendo": (
        "Opening", "Abrindo", "Ouverture"),
    "Vamos a": (
        "Going to", "Indo para", "Direction"),
    "Terminando la noche…": (
        "Ending the night…", "Terminando a noite…", "Fin de la nuit…"),
    "Entrando a la noche #…": (
        "Entering night #…", "Entrando na noite #…", "Entrée dans la nuit #…"),
    "Noche lista. Tu partida quedó como estaba.": (
        "Night ready. Your save is as it was.", "Noite pronta. Seu save ficou como estava.", "Nuit prête. Ta partie est restée intacte."),
    "Partida restaurada.": (
        "Save restored.", "Save restaurado.", "Partie restaurée."),
    "Tu partida quedó en la noche #. Se nota al cambiar de pantalla.": (
        "Your save is now on night #. Shows after a screen change.", "Seu save está na noite #. Aparece ao mudar de tela.", "Ta partie est à la nuit #. Visible au prochain écran."),
    "Las escenas guardan de verdad.": (
        "Scenes now save for real.", "As cenas agora salvam de verdade.", "Les scènes sauvegardent pour de vrai."),
    "Al volver, tu partida queda como estaba.": (
        "On return, your save stays as it was.", "Ao voltar, seu save fica como estava.", "Au retour, ta partie reste intacte."),
    "Ahora tienes $#": (
        "You now have $#", "Agora você tem $#", "Tu as maintenant $#"),
    "Abre Pizzeria Simulator.": (
        "Open Pizzeria Simulator.", "Abra o Pizzeria Simulator.", "Ouvre Pizzeria Simulator."),
    "Termina primero la escena que abriste.": (
        "Finish the scene you opened first.", "Termine primeiro a cena que abriu.", "Termine d'abord la scène ouverte."),
    "Empieza desde el título, la tienda, el blueprint o la noche.": (
        "Start from the title, shop, blueprint or a night.", "Comece no título, loja, blueprint ou noite.", "Commence au titre, à la boutique, au plan ou la nuit."),
    "No encuentro Pizzeria Simulator en Steam.": (
        "I can't find Pizzeria Simulator in Steam.", "Não encontro o Pizzeria Simulator na Steam.", "Pizzeria Simulator introuvable sur Steam."),
    "El juego todavía está cargando.": (
        "The game is still loading.", "O jogo ainda está carregando.", "Le jeu charge encore."),
    "No reconozco la pantalla del juego.": (
        "I don't recognise this game screen.", "Não reconheço a tela do jogo.", "Écran du jeu non reconnu."),
    "El juego está cambiando de pantalla; prueba otra vez.": (
        "The game is changing screens; try again.", "O jogo está mudando de tela; tente de novo.", "Le jeu change d'écran ; réessaie."),
    "Esta versión del juego es distinta; no salto a ciegas.": (
        "Different game version; I won't jump blindly.", "Versão diferente do jogo; não vou pular às cegas.", "Version différente ; je ne saute pas à l'aveugle."),
    "No se pudo escribir en el juego.": (
        "Couldn't write to the game.", "Não foi possível escrever no jogo.", "Impossible d'écrire dans le jeu."),
    "No se pudo leer el juego.": (
        "Couldn't read the game.", "Não foi possível ler o jogo.", "Impossible de lire le jeu."),
    "No encuentro ese objeto en la pantalla.": (
        "I can't find that object on screen.", "Não encontro esse objeto na tela.", "Objet introuvable à l'écran."),
    "El dinero se pone estando en la tienda.": (
        "Add money while in the shop.", "Adicione dinheiro estando na loja.", "Ajoute l'argent depuis la boutique."),
    "Solo funciona dentro de una noche.": (
        "Only works during a night.", "Só funciona durante uma noite.", "Fonctionne seulement pendant une nuit."),
    "La noche todavía está cargando.": (
        "The night is still loading.", "A noite ainda está carregando.", "La nuit charge encore."),
    "Ya hay un susto en marcha.": (
        "A jumpscare is already happening.", "Já há um susto em andamento.", "Un jumpscare est déjà en cours."),
    "La noche ya está terminando.": (
        "The night is already ending.", "A noite já está terminando.", "La nuit se termine déjà."),
    "No se pudo escribir en la partida.": (
        "Couldn't write to the save file.", "Não foi possível escrever no save.", "Impossible d'écrire la sauvegarde."),
    "La noche va del 1 al 6.": (
        "Nights go from 1 to 6.", "As noites vão de 1 a 6.", "Les nuits vont de 1 à 6."),
    "No encuentro tu partida. Juega un poco primero.": (
        "No save found. Play a bit first.", "Não encontro seu save. Jogue um pouco antes.", "Sauvegarde introuvable. Joue un peu d'abord."),
    "Espera a que cargue la noche.": (
        "Wait for the night to load.", "Espere a noite carregar.", "Attends que la nuit charge."),
    "No se pudo abrir el proceso # (código #).": (
        "Couldn't open process # (code #).", "Não foi possível abrir o processo # (código #).", "Impossible d'ouvrir le processus # (code #)."),
    "Sonidos de": (
        "Sounds of", "Sons de", "Sons de"),
    "Buscar:": (
        "Search:", "Buscar:", "Chercher :"),
    "▶ Reproducir": (
        "▶ Play", "▶ Tocar", "▶ Lire"),
    "■ Parar": (
        "■ Stop", "■ Parar", "■ Arrêter"),
    "Guardar todos…": (
        "Save all…", "Salvar todos…", "Tout enregistrer…"),
    "Seguir con el siguiente": (
        "Play next automatically", "Tocar o próximo", "Enchaîner"),
    "Volumen": (
        "Volume", "Volume", "Volume"),
    "Doble clic en un sonido para oírlo.": (
        "Double-click a sound to hear it.", "Clique duas vezes em um som para ouvir.", "Double-clique sur un son pour l'écouter."),
    "Sonando:": (
        "Playing:", "Tocando:", "Lecture :"),
    "¿En qué carpeta guardo los sonidos?": (
        "Which folder should I save the sounds in?", "Em qual pasta salvo os sons?", "Dans quel dossier enregistrer les sons ?"),
    "No pude guardar:": (
        "Couldn't save:", "Não consegui salvar:", "Échec de l'enregistrement :"),
    "Guardados # sonidos.": (
        "Saved # sounds.", "# sons salvos.", "# sons enregistrés."),
    "No pude convertir este sonido:": (
        "Couldn't convert this sound:", "Não consegui converter este som:", "Conversion impossible :"),
    "No pude leer los sonidos de": (
        "Couldn't read the sounds of", "Não consegui ler os sons de", "Impossible de lire les sons de"),
    "No pude preparar el sonido:": (
        "Couldn't prepare the sound:", "Não consegui preparar o som:", "Impossible de préparer le son :"),
    "Rescate": (
        "Salvage", "Resgate", "Récupération"),
    "Galería": (
        "Gallery", "Galeria", "Galerie"),
    "Pizzería": (
        "Pizzeria", "Pizzaria", "Pizzeria"),
    "Que no se enoje": (
        "Keep it calm", "Manter calmo", "Le garder calme"),
    "Descarga infinita": (
        "Infinite shock", "Choque infinito", "Décharge infinie"),
    "Sin riesgo": (
        "No risk", "Sem risco", "Sans risque"),
    "Pizzería perfecta": (
        "Perfect pizzeria", "Pizzaria perfeita", "Pizzeria parfaite"),
    "Dinero (en la tienda)": (
        "Money (in the shop)", "Dinheiro (na loja)", "Argent (en boutique)"),
    "En el blueprint": (
        "In the blueprint", "No blueprint", "Sur le plan"),
    "Para la noche": (
        "For the night", "Para a noite", "Pour la nuit"),
    "¿Seguro? Cambia tu partida": (
        "Sure? Changes your save", "Certeza? Muda seu save", "Sûr ? Change ta partie"),
    "Mejoras de oficina gratis": (
        "Free office upgrades", "Melhorias grátis", "Améliorations gratuites"),
    "Impresora, internet y técnico.": (
        "Printer, internet and handyman.", "Impressora, internet e técnico.", "Imprimante, internet et technicien."),
    "¿A quién rescatas?": (
        "Who are you salvaging?", "Quem você resgata?", "Qui récupères-tu ?"),
    "Jugar rescate >": (
        "Play salvage >", "Jogar resgate >", "Jouer >"),
    "Agresividad": (
        "Aggression", "Agressividade", "Agressivité"),
    "¡TE VA A ATACAR!": (
        "IT'S GOING TO ATTACK!", "VAI TE ATACAR!", "IL VA ATTAQUER !"),
    "Premio": (
        "Reward", "Prêmio", "Prime"),
    "Plano de audio": (
        "Audio blueprint", "Planta de áudio", "Plan audio"),
    "Página 4 (sin usar)": (
        "Page 4 (unused)", "Página 4 (não usada)", "Page 4 (inutilisée)"),
    "Anuncio #": (
        "Advert #", "Anúncio #", "Publicité #"),
    "No pude leer esa imagen.": (
        "Couldn't read that image.", "Não consegui ler essa imagem.", "Image illisible."),
    "Abriendo el rescate…": (
        "Opening the salvage…", "Abrindo o resgate…", "Ouverture…"),
    "Se aplica en el rescate.": (
        "Applies during the salvage.", "Vale no resgate.", "S'applique pendant la récupération."),
    "Se aplica en el blueprint.": (
        "Applies in the blueprint.", "Vale no blueprint.", "S'applique sur le plan."),
    "Mejoras puestas. Se notan en la próxima noche.": (
        "Upgrades on. You'll see them next night.", "Melhorias ativadas. Aparecem na próxima noite.", "Améliorations actives dès la prochaine nuit."),
    "Solo funciona dentro de un rescate.": (
        "Only works during a salvage.", "Só funciona durante um resgate.", "Seulement pendant une récupération."),
    "Solo funciona en el modo blueprint.": (
        "Only works in blueprint mode.", "Só funciona no modo blueprint.", "Seulement en mode plan."),
    "El rescate va del 1 al 4.": (
        "Salvages go from 1 to 4.", "Os resgates vão de 1 a 4.", "Les récupérations vont de 1 à 4."),
    "Demandas": (
        "Lawsuits", "Processos", "Procès"),
    "Animatrónicos": (
        "Animatronics", "Animatrônicos", "Animatroniques"),
    "Planos": (
        "Blueprints", "Plantas", "Plans"),
    "Papeles": (
        "Papers", "Papéis", "Papiers"),
    "Sin usar": (
        "Unused", "Não usado", "Inutilisé"),
    "Postura #": (
        "Pose #", "Pose #", "Pose #"),
    "Demanda #": (
        "Lawsuit #", "Processo #", "Procès #"),
    "Bono de $30,000 (sin usar)": (
        "$30,000 bonus (unused)", "Bônus de $30,000 (não usado)", "Bonus de $30,000 (inutilisé)"),
    "Estrella sin usar": (
        "Unused star", "Estrela não usada", "Étoile inutilisée"),
    "Ver una demanda (práctica)": (
        "View a lawsuit (practice)", "Ver um processo (treino)", "Voir un procès (essai)"),
    "Quitar mis demandas": (
        "Clear my lawsuits", "Apagar meus processos", "Annuler mes procès"),
    "Abriendo la demanda…": (
        "Opening the lawsuit…", "Abrindo o processo…", "Ouverture du procès…"),
    "Ya no tienes demandas pendientes.": (
        "No pending lawsuits now.", "Sem processos pendentes.", "Plus aucun procès en attente."),
    "Hay 10 hojas de demanda.": (
        "There are 10 lawsuit sheets.", "Há 10 folhas de processo.", "Il y a 10 feuilles de procès."),
    "Equipo": (
        "Party", "Equipe", "Équipe"),
    "Pelea": (
        "Battle", "Luta", "Combat"),
    "Mapa": (
        "Map", "Mapa", "Carte"),
    "Enemigos": (
        "Enemies", "Inimigos", "Ennemis"),
    "Jefes": (
        "Bosses", "Chefes", "Boss"),
    "Rivales": (
        "Rivals", "Rivais", "Rivaux"),
    "Vida infinita": (
        "Infinite health", "Vida infinita", "Vie infinie"),
    "Ganar ya": (
        "Win now", "Vencer já", "Gagner"),
    "Nivel": (
        "Level", "Nível", "Niveau"),
    "Poner a todos": (
        "Set everyone", "Aplicar a todos", "À tout le monde"),
    "¿Seguro?": (
        "Sure?", "Certeza?", "Sûr ?"),
    "Chips y bytes": (
        "Chips and bytes", "Chips e bytes", "Puces et bytes"),
    "Fichas": (
        "Tokens", "Fichas", "Jetons"),
    "Trofeos": (
        "Trophies", "Troféus", "Trophées"),
    "Toca una carita para darle el nivel solo a ese.": (
        "Click a face to set that one only.", "Clique num rosto para mudar só esse.", "Clique une tête pour lui seul."),
    "Durante la pelea": (
        "During the battle", "Durante a luta", "Pendant le combat"),
    "La pelea se abre caminando por el mapa grande.": (
        "Battles start while walking the big map.", "A luta começa andando pelo mapa grande.", "Le combat démarre sur la grande carte."),
    "Viajar a un rincón": (
        "Travel to a spot", "Ir a um canto", "Aller à un endroit"),
    "Mapa grande": (
        "Big map", "Mapa grande", "Grande carte"),
    "Minas": (
        "Mines", "Minas", "Mines"),
    "La llave": (
        "The key", "A chave", "La clé"),
    "La perla": (
        "The pearl", "A pérola", "La perle"),
    "Chipper": (
        "Chipper", "Chipper", "Chipper"),
    "Sala de las frases": (
        "Quote room", "Sala das frases", "Salle aux phrases"),
    "Estabas en una pared: te saqué al hueco más cercano.": (
        "You were inside a wall: moved you to the nearest open spot.",
        "Você estava numa parede: levei você ao espaço livre mais perto.",
        "Tu étais dans un mur : je t'ai mis à l'endroit libre le plus proche."),
    "Zonas": (
        "Areas", "Áreas", "Zones"),
    "Toca una zona para viajar allí.": (
        "Tap an area to travel there.", "Toque numa área para viajar até lá.", "Touche une zone pour y aller."),
    "Volver al mapa grande": (
        "Back to the overworld", "Voltar ao mapa grande", "Retour à la carte"),
    "Volviendo al mapa grande.": (
        "Going back to the overworld.", "Voltando ao mapa grande.", "Retour à la carte."),
    "Ahora no estás en una zona del código.": (
        "You are not in a code area right now.", "Você não está numa área do código agora.",
        "Tu n'es pas dans une zone du code."),
    "Zonas del código": (
        "Code areas", "Áreas do código", "Zones du code"),
    "De las zonas del código se vuelve con el botón de arriba.": (
        "Use the button above to get back from the code areas.", "Das áreas do código volta-se com o botão acima.",
        "Le bouton ci-dessus permet de revenir des zones du code."),
    "Primero vuelve al mapa grande para saber qué partida está abierta.": (
        "Go back to the overworld first, so the open save slot is known.",
        "Volte primeiro ao mapa grande para saber qual partida está aberta.",
        "Reviens d'abord à la carte pour savoir quelle sauvegarde est ouverte."),
    "Salas": (
        "Rooms", "Salas", "Salles"),
    "Herramientas": (
        "Tools", "Ferramentas", "Outils"),
    "Batería": (
        "Battery", "Bateria", "Batterie"),
    "Entra a la partida.": (
        "Start a game.", "Entre na partida.", "Entre dans une partie."),
    "Logros activados": (
        "Achievements on", "Conquistas ativadas", "Succès activés"),
    "Logros bloqueados": (
        "Achievements blocked", "Conquistas bloqueadas", "Succès bloqués"),
    "Guardar imágenes": (
        "Save images", "Salvar imagens", "Enregistrer les images"),
    "Explorador": (
        "Explorer", "Explorador", "Explorateur"),
    "Con trucos puestos no se ganan logros, salvo que los actives.": (
        "With cheats on you earn no achievements unless you turn them on.", "Com truques não se ganham conquistas, a menos que as ative.", "Avec des triches, aucun succès sauf si tu les actives."),
    "Entra a la partida para ver las salas.": (
        "Start a game to see the rooms.", "Entre na partida para ver as salas.", "Entre dans une partie pour voir les salles."),
    "Tomar foto a todas las salas": (
        "Photograph every room", "Fotografar todas as salas", "Photographier toutes les salles"),
    "Sin foto todavía": (
        "No photo yet", "Ainda sem foto", "Pas encore de photo"),
    "Volver": (
        "Back", "Voltar", "Retour"),
    "Antes guardo una copia de tu partida.": (
        "I back up your save first.", "Antes faço uma cópia do seu jogo salvo.", "Je sauvegarde d'abord ta partie."),
    "El juego no contesta. Si acabas de instalar, ciérralo y ábrelo otra vez.": (
        "The game is not answering. If you just installed, close it and open it again.",
        "O jogo não responde. Se acabou de instalar, feche e abra de novo.",
        "Le jeu ne répond pas. Si tu viens d'installer, ferme-le et rouvre-le."),
    "Linterna infinita": (
        "Infinite flashlight", "Lanterna infinita", "Lampe torche infinie"),
    "Modo dios": (
        "God mode", "Modo deus", "Mode dieu"),
    "Super velocidad": (
        "Super speed", "Super velocidade", "Super vitesse"),
    "Animatrónicos quietos": (
        "Frozen animatronics", "Animatrônicos parados", "Animatroniques immobiles"),
    'Ver datos en pantalla': (
        'Show data on screen',
        'Ver dados na tela',
        'Afficher des données'),
    'Animatrónicos (info general)': (
        'Animatronics (overview)',
        'Animatrônicos (geral)',
        "Animatroniques (vue d'ensemble)"),
    'Locura': (
        'Insanity',
        'Loucura',
        'Folie'),
    'Respiración': (
        'Breathing',
        'Respiração',
        'Respiration'),
    'Ruido': (
        'Noise',
        'Barulho',
        'Bruit'),
    'Generador': (
        'Generator',
        'Gerador',
        'Générateur'),
    'Condiciones de final': (
        'Ending conditions',
        'Condições do final',
        'Conditions de fin'),
    'Logros': (
        'Achievements',
        'Conquistas',
        'Succès'),
    'Bonnie morado': (
        'Purple Bonnie',
        'Bonnie roxo',
        'Bonnie violet'),
    'Bonnie y Chica': (
        'Bonnie and Chica',
        'Bonnie e Chica',
        'Bonnie et Chica'),
    'Dormir a Bonnie': (
        'Put Bonnie to sleep',
        'Colocar Bonnie para dormir',
        'Endormir Bonnie'),
    'Despertar a Bonnie': (
        'Wake Bonnie up',
        'Acordar o Bonnie',
        'Réveiller Bonnie'),
    'Encender a Bonnie': (
        'Turn Bonnie on',
        'Ligar o Bonnie',
        'Activer Bonnie'),
    'Que Bonnie me persiga': (
        'Make Bonnie chase me',
        'Fazer o Bonnie me perseguir',
        'Que Bonnie me poursuive'),
    'Hacer ruido (atraerlo)': (
        'Make noise (lure him)',
        'Fazer barulho (atraí-lo)',
        "Faire du bruit (l'attirer)"),
    'Que Chica me busque': (
        'Make Chica look for me',
        'Fazer a Chica me procurar',
        'Que Chica me cherche'),
    'Preparar un susto': (
        'Prepare a jumpscare',
        'Preparar um susto',
        'Préparer un jumpscare'),
    'Mundo': (
        'World',
        'Mundo',
        'Monde'),
    'Encender todas las luces': (
        'Turn all lights on',
        'Acender todas as luzes',
        'Allumer toutes les lumières'),
    'Apagar todas las luces': (
        'Turn all lights off',
        'Apagar todas as luzes',
        'Éteindre toutes les lumières'),
    'Encender luz de esta sala': (
        "Turn this room's light on",
        'Acender a luz desta sala',
        'Allumer la lumière de cette salle'),
    'Apagar luz de esta sala': (
        "Turn this room's light off",
        'Apagar a luz desta sala',
        'Éteindre la lumière de cette salle'),
    'Abrir todas las puertas': (
        'Open all doors',
        'Abrir todas as portas',
        'Ouvrir toutes les portes'),
    'Desatascarme': (
        'Get me unstuck',
        'Me destravar',
        'Me débloquer'),
    'Jugador y objetos': (
        'Player and items',
        'Jogador e objetos',
        'Joueur et objets'),
    'Rellenar batería': (
        'Refill battery',
        'Recarregar bateria',
        'Recharger la batterie'),
    'Ganar el minijuego actual': (
        'Win the current minigame',
        'Vencer o minijogo atual',
        'Gagner le mini-jeu en cours'),
    'Su modo dios (sí / no)': (
        "The game's god mode (on / off)",
        'Modo deus do jogo (sim / não)',
        'Mode dieu du jeu (oui / non)'),
    'Velocidad normal de dev': (
        'Developer speed',
        'Velocidade de dev',
        'Vitesse de développeur'),
    'Darme un objeto...': (
        'Give me an item...',
        'Me dar um objeto...',
        'Me donner un objet...'),
    'Usar un objeto...': (
        'Use an item...',
        'Usar um objeto...',
        'Utiliser un objet...'),
    'Pantalla': (
        'Screen',
        'Tela',
        'Écran'),
    'Brillo...': (
        'Brightness...',
        'Brilho...',
        'Luminosité...'),
    'Brillo #': (
        'Brightness #',
        'Brilho #',
        'Luminosité #'),
    'Límite de FPS...': (
        'FPS limit...',
        'Limite de FPS...',
        'Limite de FPS...'),
    'FPS #': (
        'FPS #',
        'FPS #',
        'FPS #'),
    'Peligrosas (tocan la partida)': (
        'Dangerous (touch your save)',
        'Perigosas (mexem no save)',
        'Dangereux (touchent la partie)'),
    'Ganar la noche': (
        'Win the night',
        'Vencer a noite',
        'Gagner la nuit'),
    'Termina la noche como ganada y el juego puede guardarlo.': (
        'Ends the night as won, and the game may save it.',
        'Termina a noite como vencida e o jogo pode salvar.',
        "Termine la nuit en victoire, et le jeu peut l'enregistrer."),
    'Perder la noche': (
        'Lose the night',
        'Perder a noite',
        'Perdre la nuit'),
    'Te atrapan ahora mismo.': (
        'You get caught right now.',
        'Você é pego agora mesmo.',
        'Tu te fais attraper tout de suite.'),
    'Cargar noche en la casa...': (
        'Load a night at the house...',
        'Carregar noite na casa...',
        'Charger une nuit à la maison...'),
    'Casa, noche #': (
        'House, night #',
        'Casa, noite #',
        'Maison, nuit #'),
    'Empieza una partida desde ahí y PISA tu progreso actual.': (
        'Starts a game from there and OVERWRITES your current progress.',
        'Começa um jogo dali e SOBRESCREVE seu progresso atual.',
        'Démarre une partie de là et ÉCRASE ta progression actuelle.'),
    'Cargar noche en la pizzería...': (
        'Load a night at the pizzeria...',
        'Carregar noite na pizzaria...',
        'Charger une nuit à la pizzeria...'),
    'Pizzería, noche #': (
        'Pizzeria, night #',
        'Pizzaria, noite #',
        'Pizzeria, nuit #'),
    'Cargar episodio...': (
        'Load episode...',
        'Carregar episódio...',
        'Charger un épisode...'),
    'Episodio #': (
        'Episode #',
        'Episódio #',
        'Épisode #'),
    'Cargar una escena...': (
        'Load a scene...',
        'Carregar uma cena...',
        'Charger une scène...'),
    'Cambiar dificultad...': (
        'Change difficulty...',
        'Mudar dificuldade...',
        'Changer la difficulté...'),
    'Dificultad #': (
        'Difficulty #',
        'Dificuldade #',
        'Difficulté #'),
    'Cambia la dificultad de tu partida y la guarda.': (
        "Changes your save's difficulty and saves it.",
        'Muda a dificuldade do seu jogo e salva.',
        "Change la difficulté de ta partie et l'enregistre."),
    'Guardar en ranura...': (
        'Save to slot...',
        'Salvar no espaço...',
        'Sauvegarder dans un emplacement...'),
    'Guardar en ranura #': (
        'Save to slot #',
        'Salvar no espaço #',
        "Sauvegarder dans l'emplacement #"),
    'Sobrescribe lo que haya en esa ranura.': (
        'Overwrites whatever is in that slot.',
        'Sobrescreve o que houver nesse espaço.',
        "Écrase ce qu'il y a dans cet emplacement."),
    'Cargar ranura...': (
        'Load slot...',
        'Carregar espaço...',
        'Charger un emplacement...'),
    'Cargar ranura #': (
        'Load slot #',
        'Carregar espaço #',
        "Charger l'emplacement #"),
    'Cambia a la partida de esa ranura.': (
        'Switches to the game in that slot.',
        'Muda para o jogo desse espaço.',
        'Passe à la partie de cet emplacement.'),
    'Olvidar un objeto usado...': (
        'Forget a used object...',
        'Esquecer um objeto usado...',
        'Oublier un objet utilisé...'),
    'Borrar mis logros': (
        'Delete my achievements',
        'Apagar minhas conquistas',
        'Effacer mes succès'),
    'Borra los logros del juego. No se puede deshacer.': (
        "Deletes the game's achievements. This cannot be undone.",
        'Apaga as conquistas do jogo. Não dá para desfazer.',
        'Efface les succès du jeu. Irréversible.'),
    'Esto te da TODOS los logros en tu cuenta (Steam, Epic o donde tengas el juego). ¿Quieres seguir?': (
        'This gives you ALL achievements on your account (Steam, Epic or wherever you own the game). Continue?',
        'Isto te dá TODAS as conquistas na sua conta (Steam, Epic ou onde você tiver o jogo). Quer continuar?',
        'Ceci te donne TOUS les succès sur ton compte (Steam, Epic ou là où tu as le jeu). Continuer ?'),
    'Sí, quiero seguir': (
        'Yes, continue',
        'Sim, quero continuar',
        'Oui, continuer'),
    'NO se puede deshacer. Se quedan en tu cuenta para siempre y ya no podrás ganarlos jugando. ¿Seguro?': (
        'This CANNOT be undone. They stay on your account forever and you can no longer earn them by playing. Sure?',
        'NÃO dá para desfazer. Ficam na sua conta para sempre e você não poderá mais ganhá-las jogando. Tem certeza?',
        'IRRÉVERSIBLE. Ils restent sur ton compte pour toujours et tu ne pourras plus les gagner en jouant. Sûr ?'),
    'Sí, estoy seguro': (
        "Yes, I'm sure",
        'Sim, tenho certeza',
        'Oui, je suis sûr'),
    'Último aviso: es tu cuenta y lo haces bajo tu responsabilidad. ¿Lo hago?': (
        'Last warning: it is your account and your responsibility. Do it?',
        'Último aviso: a conta é sua e a responsabilidade também. Faço?',
        "Dernier avertissement : c'est ton compte et ta responsabilité. Je le fais ?"),
    'SÍ, DAME TODOS LOS LOGROS': (
        'YES, GIVE ME ALL ACHIEVEMENTS',
        'SIM, ME DÊ TODAS AS CONQUISTAS',
        'OUI, DONNE-MOI TOUS LES SUCCÈS'),
    'Salta a esa escena suelta: el juego puede quedarse en gris o romperse hasta que lo cierres. Puedes perder lo que no esté guardado.': (
        'Jumps to that single scene: the game may turn grey or break until you close it. You may lose unsaved progress.',
        'Pula para essa cena solta: o jogo pode ficar cinza ou quebrar até você fechar. Você pode perder o que não foi salvo.',
        "Saute à cette scène isolée : le jeu peut rester gris ou se casser jusqu'à ce que tu le fermes. Tu peux perdre ce qui n'est pas enregistré."),
    'El juego olvida que ya usaste ese objeto.': (
        'The game forgets you already used that object.',
        'O jogo esquece que você já usou esse objeto.',
        'Le jeu oublie que tu as déjà utilisé cet objet.'),
    'Trainer de Into the Pit': (
        'Into the Pit trainer',
        'Trainer do Into the Pit',
        "Trainer d'Into the Pit"),
    'No encuentro el juego. Pulsa Localizar juego en su tarjeta y elige FNaFIntoThePit.exe.': (
        "I can't find the game. Press Locate game on its card and choose FNaFIntoThePit.exe.",
        'Não encontro o jogo. Aperte Localizar jogo no cartão e escolha FNaFIntoThePit.exe.',
        'Jeu introuvable. Appuie sur Localiser le jeu sur sa carte et choisis FNaFIntoThePit.exe.'),
    'Cierra Into the Pit y pulsa Trainer otra vez para instalarlo.': (
        'Close Into the Pit and press Trainer again to install it.',
        'Feche o Into the Pit e aperte Trainer de novo para instalar.',
        "Ferme Into the Pit et appuie encore sur Trainer pour l'installer."),
    'Hay que instalar el trainer en el juego. Añade nuestro trainer y lo apunta en la lista de arranque del juego, en:': (
        "The trainer needs to be installed in the game. It adds our trainer and lists it in the game's startup files, in:",
        'É preciso instalar o trainer no jogo. Ele adiciona nosso trainer e o inclui na lista de inicialização do jogo, em:',
        "Il faut installer le trainer dans le jeu. Cela ajoute notre trainer et l'inscrit dans la liste de démarrage du jeu, dans :"),
    '¿Instalar?': (
        'Install?',
        'Instalar?',
        'Installer ?'),
    'Instalado. Abre Into the Pit y verás el botón TRAINER encima del juego.': (
        'Installed. Open Into the Pit and you will see the TRAINER button over the game.',
        'Instalado. Abra o Into the Pit e você verá o botão TRAINER sobre o jogo.',
        'Installé. Ouvre Into the Pit et tu verras le bouton TRAINER par-dessus le jeu.'),
    'Windows no me dejó escribir en la carpeta del juego. Cierra Into the Pit y prueba otra vez; si sigue, abre el launcher como administrador.': (
        'Windows did not let me write to the game folder. Close Into the Pit and try again; if it persists, run the launcher as administrator.',
        'O Windows não me deixou escrever na pasta do jogo. Feche o Into the Pit e tente de novo; se continuar, abra o launcher como administrador.',
        "Windows m'a refusé l'écriture dans le dossier du jeu. Ferme Into the Pit et réessaie ; sinon, lance le launcher en administrateur."),
    'No pude instalar el trainer': (
        'I could not install the trainer',
        'Não consegui instalar o trainer',
        "Impossible d'installer le trainer"),
    'No pude copiar tu partida, así que no hago nada': (
        "I could not back up your save, so I'm doing nothing",
        'Não consegui copiar seu jogo salvo, então não faço nada',
        'Impossible de copier ta partie, je ne fais donc rien'),
    "Sí, hacerlo": (
        "Yes, do it", "Sim, fazer", "Oui, le faire"),
    "No, cancelar": (
        "No, cancel", "Não, cancelar", "Non, annuler"),
    "No, mejor no": (
        "No, better not", "Não, melhor não", "Non, mieux vaut pas"),
    "Todos los logros": (
        "All achievements", "Todas as conquistas", "Tous les succès"),
    "La lista está vacía. Entra a la partida y vuelve a abrirla.": (
        "The list is empty. Start a game and open it again.", "A lista está vazia. Entre na partida e abra de novo.", "La liste est vide. Entre dans une partie et rouvre-la."),
    "Herramientas de desarrollador": (
        "Developer tools", "Ferramentas de desenvolvedor", "Outils de développeur"),
    "Conseguir las 3 estrellas": (
        "Get all 3 stars", "Conseguir as 3 estrelas", "Obtenir les 3 étoiles"),
    "Te da las 3 estrellas de la pantalla de título y se quedan guardadas en tu partida.": (
        "Gives you the 3 title screen stars and they stay in your save.", "Dá as 3 estrelas da tela inicial e elas ficam salvas no seu jogo.", "Donne les 3 étoiles de l'écran titre, et elles restent dans ta sauvegarde."),
    "Atravesar paredes": (
        "Walk through walls", "Atravessar paredes", "Traverser les murs"),
    "Con las teclas WASD o las flechas.": (
        "With WASD or the arrow keys.", "Com WASD ou as setas.", "Avec ZQSD/WASD ou les flèches."),
    "Para viajar a un rincón, ponte en el mapa grande.": (
        "To travel to a spot, be on the big map.", "Para viajar, esteja no mapa grande.", "Pour voyager, sois sur la grande carte."),
    "Final normal": (
        "Normal ending", "Final normal", "Fin normale"),
    "Final difícil": (
        "Hard ending", "Final difícil", "Fin difficile"),
    "Final de Chipper": (
        "Chipper ending", "Final do Chipper", "Fin de Chipper"),
    "Final del arcoíris": (
        "Rainbow ending", "Final do arco-íris", "Fin arc-en-ciel"),
    "Los relojes": (
        "The clocks", "Os relógios", "Les horloges"),
    "Fredbear": (
        "Fredbear", "Fredbear", "Fredbear"),
    "El viejo": (
        "The old man", "O velho", "Le vieil homme"),
    "Pesca": (
        "Fishing", "Pesca", "Pêche"),
    "Los 48 a ese nivel. Entra a PARTY para verlo.": (
        "All 48 set. Open PARTY to see it.", "Os 48 prontos. Abra PARTY.", "Les 48 prêts. Ouvre PARTY."),
    "Listo. Entra a PARTY para verlo.": (
        "Done. Open PARTY to see it.", "Pronto. Abra PARTY.", "Fait. Ouvre PARTY."),
    "Trofeos puestos. Se ven al volver al título.": (
        "Trophies set. Go back to the title.", "Troféus prontos. Volte ao título.", "Trophées mis. Retourne au titre."),
    "Todos los chips y bytes. Míralos en sus menús.": (
        "All chips and bytes. Check their menus.", "Todos os chips e bytes. Veja nos menus.", "Toutes les puces et bytes. Voir les menus."),
    "Fichas añadidas.": (
        "Tokens added.", "Fichas adicionadas.", "Jetons ajoutés."),
    "Pelea contra": (
        "Battle vs", "Luta contra", "Combat contre"),
    "Abre FNaF World.": (
        "Open FNaF World.", "Abra o FNaF World.", "Ouvre FNaF World."),
    "Primero pulsa Localizar juego en la tarjeta de FNaF World.": (
        "First use Locate game on the FNaF World card.", "Primeiro use Localizar jogo no cartão.", "Utilise d'abord Localiser le jeu sur la carte."),
    "Ponte a caminar por el mapa grande.": (
        "Go walk on the big map.", "Vá andar no mapa grande.", "Va marcher sur la grande carte."),
    "El mapa todavía está cargando; prueba otra vez.": (
        "The map is still loading; try again.", "O mapa ainda está carregando.", "La carte charge encore."),
    "Ya estás en una batalla.": (
        "You're already in a battle.", "Você já está numa luta.", "Tu es déjà en combat."),
    "No encuentro el guardado de FNaF World (juega una vez y guarda).": (
        "No FNaF World save found (play and save once).", "Save não encontrado (jogue e salve).", "Sauvegarde introuvable (joue et sauvegarde)."),
    "No encuentro el guardado de trofeos de FNaF World.": (
        "No trophy save found.", "Save de troféus não encontrado.", "Sauvegarde des trophées introuvable."),
    "Toca una carita y un nivel.": (
        "Click a face and a level.", "Clique num rosto e num nível.", "Clique une tête et un niveau."),
    "El elegido tiene ahora nivel": (
        "The selected one is now level", "O escolhido está no nível", "Le choisi est au niveau"),
    "Ahora toca una carita, o «Poner a todos».": (
        "Now click a face, or “Set everyone”.", "Agora clique num rosto, ou “Aplicar a todos”.", "Clique une tête, ou « À tout le monde »."),
    "Ahora toca un nivel.": (
        "Now click a level.", "Agora clique num nível.", "Clique un niveau."),
    "Elige un nivel primero.": (
        "Pick a level first.", "Escolha um nível primeiro.", "Choisis d'abord un niveau."),
    "Nivel puesto.": (
        "Level set.", "Nível aplicado.", "Niveau appliqué."),
    "Los 48 a ese nivel.": (
        "All 48 set to that level.", "Os 48 nesse nível.", "Les 48 à ce niveau."),
    "Partida": (
        "Save", "Save", "Partie"),
    "El juego está en la partida": (
        "The game is on save", "O jogo está no save", "Le jeu est sur la partie"),
}


def _load_trainers() -> list:
    from i18n_trainers import ROWS
    patterns = []
    for line in ROWS.split("\n"):
        parts = [part.replace("\\n", "\n") for part in line.split("|")]
        if len(parts) != 4:
            continue
        es, translations = parts[0], tuple(parts[1:])
        if "{}" in es:
            regex = re.escape(es).replace(re.escape("{}"), "(.+?)").replace(re.escape("#"), r"(\d+)")
            patterns.append((len(es.replace("{}", "")), es, re.compile(regex, re.S), translations))
        else:
            TEXTS.setdefault(es, translations)
    return [p[1:] for p in sorted(patterns, key=lambda p: -p[0])]


def _tr_parts(text: str, i: int) -> str:
    for key, regex, translations in _PATTERNS:
        found = regex.fullmatch(text)
        if not found:
            continue
        values = {"{}": [], "#": []}
        for kind, value in zip(re.findall(r"\{\}|#", key), found.groups()):
            values[kind].append(tr(value) if kind == "{}" else value)
        return re.sub(r"\{\}|#", lambda m: values[m.group()].pop(0) if values[m.group()] else m.group(),
                      translations[i])
    if "\n" in text:
        return "\n".join(tr(line) for line in text.split("\n"))
    return text


_PATTERNS = _load_trainers()
