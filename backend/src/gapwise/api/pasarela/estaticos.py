"""Textos de ejemplo propios (RF-17). Escritos para Gapwise: nada viene de FCE ni de otros corpus."""

from __future__ import annotations

from gapwise.api.esquemas import TextoEjemplo

EJEMPLOS: tuple[TextoEjemplo, ...] = (
    TextoEjemplo(
        id="en-fin-de-semana",
        idioma="en",
        titulo="Inglés: un fin de semana",
        texto=(
            "Last weekend I went to the beach with my friends. The weather was great, so we swam "
            "in the sea and played volleyball. In the evening we cooked dinner together and talked "
            "until late. I would like to do it again next month."
        ),
    ),
    TextoEjemplo(
        id="en-trabajo-remoto",
        idioma="en",
        titulo="Inglés: trabajar desde casa",
        texto=(
            "Working from home has changed the way many people organise their day. Although it saves "
            "time on commuting, it can be difficult to separate work from personal life. If companies "
            "offered more flexible schedules, employees might feel less stressed and more productive."
        ),
    ),
    TextoEjemplo(
        id="es-fin-de-semana",
        idioma="es",
        titulo="Español: un fin de semana",
        texto=(
            "El sábado pasado fui al mercado con mi hermana. Compramos fruta, pan y un poco de queso, "
            "y después comimos en casa de mis abuelos. Por la tarde dimos un paseo por el parque "
            "y volvimos tarde porque estábamos muy cansadas."
        ),
    ),
    TextoEjemplo(
        id="es-ciudades",
        idioma="es",
        titulo="Español: vivir en la ciudad",
        texto=(
            "Aunque la vida en la ciudad ofrece más oportunidades laborales y culturales, muchas "
            "personas echan de menos la tranquilidad del campo. Si los alquileres fueran más baratos, "
            "probablemente se quedarían más jóvenes en los pueblos."
        ),
    ),
    TextoEjemplo(
        id="de-wochenende",
        idioma="de",
        titulo="Alemán: das Wochenende",
        texto=(
            "Am Wochenende habe ich meine Großeltern besucht. Wir haben zusammen Kuchen gebacken und "
            "im Garten Kaffee getrunken. Am Abend bin ich mit dem Zug nach Hause gefahren und habe "
            "noch ein bisschen gelesen."
        ),
    ),
    TextoEjemplo(
        id="fr-vacances",
        idioma="fr",
        titulo="Francés: las vacaciones",
        texto=(
            "L'été dernier, nous sommes partis en vacances dans le sud de la France. Nous avons visité "
            "plusieurs petits villages, mangé dans des restaurants simples et nagé tous les matins. "
            "J'espère que nous y retournerons bientôt."
        ),
    ),
    TextoEjemplo(
        id="pt-rotina",
        idioma="pt",
        titulo="Portugués: mi rutina",
        texto=(
            "Todos os dias acordo às sete horas, tomo o pequeno-almoço e vou de autocarro para o "
            "trabalho. Ao fim da tarde gosto de caminhar junto ao rio e, quando chego a casa, "
            "preparo o jantar para a minha família."
        ),
    ),
    TextoEjemplo(
        id="it-cena",
        idioma="it",
        titulo="Italiano: una cena con amigos",
        texto=(
            "Ieri sera ho invitato alcuni amici a cena. Ho preparato una pasta al pomodoro e una "
            "torta di mele. Abbiamo mangiato, riso e ascoltato musica fino a mezzanotte, poi ognuno "
            "è tornato a casa."
        ),
    ),
)
