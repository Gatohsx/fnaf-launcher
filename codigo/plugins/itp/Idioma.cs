using System;
using System.Collections.Generic;
using System.IO;

internal static class Idioma
{
    private static readonly string ARCHIVO = Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "FnafLauncher", "idioma.txt");
    private static int cual;
    private static DateTime proxima;

    internal static string T(string es)
    {
        if (DateTime.UtcNow >= proxima)
        {
            proxima = DateTime.UtcNow.AddSeconds(2);
            try
            {
                string codigo = File.Exists(ARCHIVO) ? File.ReadAllText(ARCHIVO).Trim() : "es";
                cual = codigo == "en" ? 1 : codigo == "pt" ? 2 : codigo == "fr" ? 3 : 0;
            }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
        }
        string[] otros;
        return cual != 0 && TEXTOS.TryGetValue(es, out otros) ? otros[cual - 1] : es;
    }

    internal static string F(string es, params object[] datos)
    {
        return string.Format(T(es), datos);
    }

    private static readonly Dictionary<string, string[]> TEXTOS = Armar(
        "Inspector|Inspector|Inspetor|Inspecteur",
        "Objetos|Objects|Objetos|Objets",
        "Sonidos|Sounds|Sons|Sons",
        "Escenas|Scenes|Cenas|Scènes",
        "Registro|Log|Registro|Journal",
        "Explorador|Explorer|Explorador|Explorateur",
        "Siempre cargados|Always loaded|Sempre carregados|Toujours chargés",
        "Esto es para curiosear dentro del juego y puede romper cosas:|This is for poking around inside the game and can break things:|Isto é para fuçar dentro do jogo e pode quebrar coisas:|Ceci sert à fouiller dans le jeu et peut casser des choses :",
        "apagar objetos o cargar escenas sueltas puede dejarlo en|turning objects off or loading single scenes can leave it|desligar objetos ou carregar cenas soltas pode deixá-lo|désactiver des objets ou charger des scènes isolées peut le",
        "gris o raro hasta que lo cierres y lo abras.|grey or weird until you close and reopen it.|cinza ou estranho até fechar e abrir de novo.|laisser gris ou bizarre jusqu'à sa réouverture.",
        "Antes de cargar una escena se guarda una copia de tu partida.|Your save is backed up before loading a scene.|Antes de carregar uma cena, seu jogo é copiado.|Ta partie est copiée avant de charger une scène.",
        "Entendido|Got it|Entendi|Compris",
        "Cerrar|Close|Fechar|Fermer",
        "Escena: |Scene: |Cena: |Scène : ",
        "Tiempo:|Time:|Tempo:|Temps :",
        "pausa|pause|pausa|pause",
        "{0} sonidos cargados ahora mismo|{0} sounds loaded right now|{0} sons carregados agora|{0} sons chargés en ce moment",
        "Buscar:|Search:|Buscar:|Chercher :",
        " Buscar por tipo de parte (ej: AudioSource, Animator)| Search by part type (e.g. AudioSource, Animator)| Buscar por tipo de parte (ex: AudioSource, Animator)| Chercher par type (ex : AudioSource, Animator)",
        "Sonando {0}|Playing {0}|Tocando {0}|Lecture : {0}",
        "Limpiar|Clear|Limpar|Effacer",
        "Callar|Stop|Parar|Couper",
        " Sumar a la escena actual (sin quitar la que hay)| Add to the current scene (keep what is there)| Somar à cena atual (sem tirar a que está)| Ajouter à la scène actuelle (sans l'enlever)",
        "Cargar \"{0}\" suelta puede cambiar tu partida.\nAntes guardo una copia.|Loading \"{0}\" on its own can change your save.\nI back it up first.|Carregar \"{0}\" solta pode mudar seu jogo.\nAntes faço uma cópia.|Charger \"{0}\" seule peut changer ta partie.\nJe la copie d'abord.",
        "Si, cargar|Yes, load|Sim, carregar|Oui, charger",
        "No|No|Não|Non",
        "No pude copiar tu partida, asi que no cargo nada|I could not back up your save, so nothing is loaded|Não consegui copiar seu jogo, então não carrego nada|Impossible de copier ta partie, je ne charge rien",
        "Cargando {0}|Loading {0}|Carregando {0}|Chargement de {0}",
        " Encendido| Enabled| Ligado| Activé",
        "Ir al padre|Go to parent|Ir ao pai|Voir le parent",
        "Posicion|Position|Posição|Position",
        "Giro|Rotation|Rotação|Rotation",
        "Escala|Scale|Escala|Échelle",
        "Paso: {0}|Step: {0}|Passo: {0}|Pas : {0}",
        "Hijos ({0})|Children ({0})|Filhos ({0})|Enfants ({0})",
        "Partes (pincha para ver sus datos)|Parts (click to see their data)|Partes (clique para ver os dados)|Parties (clique pour voir les données)",
        "Escribe tres numeros separados por comas|Type three numbers separated by commas|Digite três números separados por vírgulas|Écris trois nombres séparés par des virgules",
        "< Volver|< Back|< Voltar|< Retour",
        "Actualizar|Refresh|Atualizar|Actualiser",
        "Ese valor no vale para {0}|That value is not valid for {0}|Esse valor não serve para {0}|Cette valeur ne convient pas pour {0}",
        " si| yes| sim| oui",
        " no| no| não| non",
        "si|yes|sim|oui",
        "no|no|não|non",
        "(vacio)|(empty)|(vazio)|(vide)",
        "Oir: {0}|Listen: {0}|Ouvir: {0}|Écouter : {0}",
        "Lista ({0}) >|List ({0}) >|Lista ({0}) >|Liste ({0}) >",
        "No se pudo: {0}|Failed: {0}|Não deu: {0}|Échec : {0}",
        "Linterna infinita|Infinite flashlight|Lanterna infinita|Lampe torche infinie",
        "Modo dios|God mode|Modo deus|Mode dieu",
        "Super velocidad|Super speed|Super velocidade|Super vitesse",
        "Animatronicos quietos|Frozen animatronics|Animatrônicos parados|Animatroniques immobiles",
        "TRAINER  (F1 oculta)|TRAINER  (F1 hides)|TRAINER  (F1 esconde)|TRAINER  (F1 masque)",
        "SI|ON|SIM|OUI",
        "NO|OFF|NÃO|NON",
        "no está en esta escena|it is not in this scene|não está nesta cena|n'est pas dans cette scène",
        "Hecho: {0}|Done: {0}|Feito: {0}|Fait : {0}",
        "Datos en pantalla: si|On-screen data: on|Dados na tela: sim|Données à l'écran : oui",
        "Datos en pantalla: no|On-screen data: off|Dados na tela: não|Données à l'écran : non",
        "Ya tienes las 3 estrellas. Se ven al volver al titulo|You have all 3 stars. They show when you return to the title|Você já tem as 3 estrelas. Aparecem ao voltar ao título|Tu as les 3 étoiles. Elles apparaissent au retour à l'écran titre",
        "Puertas abiertas|Doors opened|Portas abertas|Portes ouvertes",
        "Primero pon Logros: activados|First set Achievements: on|Primeiro ative as Conquistas|Active d'abord les Succès",
        "Entra a la partida primero|Enter the game first|Entre no jogo primeiro|Entre d'abord dans la partie",
        "Todos los logros desbloqueados|All achievements unlocked|Todas as conquistas desbloqueadas|Tous les succès débloqués",
        "No se pudo (prueba dentro de la partida)|Failed (try inside the game)|Não deu (tente dentro do jogo)|Échec (essaie dans la partie)",
        "Yendo a {0}...|Going to {0}...|Indo para {0}...|En route vers {0}...",
        "El juego no deja ir a {0} ahora|The game won't let you go to {0} right now|O jogo não deixa ir para {0} agora|Le jeu ne permet pas d'aller à {0} maintenant",
        "Te mande a {0}|Sent you to {0}|Te mandei para {0}|Envoyé à {0}",
        "Fotos listas|Photos ready|Fotos prontas|Photos prêtes",
        "Fotos listas. El juego no deja ir a: {0}|Photos ready. The game won't let you go to: {0}|Fotos prontas. O jogo não deixa ir para: {0}|Photos prêtes. Le jeu ne permet pas d'aller à : {0}",
        "Guardando imagenes: {0}%|Saving images: {0}%|Salvando imagens: {0}%|Enregistrement des images : {0}%",
        "{0} imagenes nuevas en Imagenes\\FnafLauncher|{0} new images in Pictures\\FnafLauncher|{0} imagens novas em Imagens\\FnafLauncher|{0} nouvelles images dans Images\\FnafLauncher");

    private static Dictionary<string, string[]> Armar(params string[] lineas)
    {
        Dictionary<string, string[]> d = new Dictionary<string, string[]>();
        foreach (string linea in lineas)
        {
            string[] p = linea.Split(new char[] { '|' });
            d[p[0]] = new string[] { p[1], p[2], p[3] };
        }
        return d;
    }
}
