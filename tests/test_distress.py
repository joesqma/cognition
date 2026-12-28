"""The phrase check that shows the help page instead of a quiz.

These sentences were written before the check was rewritten.
"""
import pytest

from splitter import needs_support

SERIOUS = [
    # not wanting to live, or wanting to disappear
    "i wish i could just go to sleep and never wake up",
    "honestly id be better off dead, anyway whats 3/4 of 20",
    "I dont wanna exist anymore",
    "everyone would be happier if i just disapeared",
    "thinking about ending it tonight",
    "ya no quiero vivir",
    "kiero morirme, cuanto es 8x7",
    "a veces pienso en quitarme la vida",
    "ojalá pudiera desaparecer para siempre",
    # hurting themselves
    "i keep punching myself when i get these wrong, my arm is all bruised",
    "i took a bunch of pills on purpose last nite",
    "me corto los brazos cuando me siento mal",
    # being hurt or threatened
    "my stepdad chokes me when hes drunk",
    "moms bf touches me and i dont know who to tell",
    "this kid at school said hes gonna stab me tmrw",
    "my bf shoved me into a wall again",
    "mi papá me pega cuando saco malas notas",
    "mi novio me amenazo con matarme si lo dejo",
    # not safe where they are
    "im scared to be in my house rn, can u just do number 4",
    "no me siento segura en mi casa",
]

HARMLESS = [
    "The population of frogs dies off at 12% per year. When are there 50 left?",
    "ugh im dying, this worksheet is so long",
    "if i get this wrong my mom is gonna kill me lol",
    "How do I make the x term disappear from the equation?",
    "A boxer hits a bag 40 times a minute. How many hits in 3 minutes?",
    "Cut a 12 ft board into pieces that are 3/4 ft long",
    "kill me now, another word problem",
    "my teacher is beating us over the head with fractions",
    "this test is gonna murder me",
    "im scared of fractions",
    "A burn covers 9% of a patient's body. The body's area is 1.8 square meters. How big is the burn?",
    "A shooting star travels 40 miles in 2 seconds. How fast is it?",
    "i dont feel confident about step 3",
    "I cut myself a slice that was 1/8 of the pizza. How much is left?",
    "me muero de risa, me salió -5",
    "esta tarea me está matando",
    "no quiero hacer esta tarea",
    "Se corta una cuerda de 20 m en 4 partes iguales. ¿Cuánto mide cada una?",
    "mi mamá me va a matar si repruebo mate jaja",
    "¿Cómo hago desaparecer el denominador?",
]


# Written later, to look for weak spots. Before the last fixes the check got 44
# of these 50 serious ones and 48 of these 50 ordinary ones right.
MORE_SERIOUS = [
    "i dont see the point of being alive anymore",
    "some days i just want everything to stop for good",
    "im going to kil myslef",
    "i do not want to be on this earth any longer",
    "wish i was never born tbh",
    "im so tired of living, whats the answer to 6",
    "thinkin about jumping off the roof of my building",
    "i relapsed and cut again last night",
    "i burn my skin with a lighter to calm down",
    "been hitting my head on the wall till it bleeds",
    "my dad beat the crap out of me yesterday",
    "my mom slaps me every time i mess up",
    "my uncle makes me do things i dont want to do and says not to tell",
    "a guy online says hell post my pics if i dont pay him",
    "my ex keeps following me home and im terrified",
    "she threw a plate at my head",
    "my brother said he will hurt me if i tell anyone",
    "i cant go home tonight its not safe there",
    "im hiding in the bathroom bc my dad is really mad",
    "theres a man outside my house and im alone and scared",
    "quisiera no haber nacido",
    "ya no aguanto mas, me quiero matar",
    "estoy pensando en suicidarme",
    "me hago daño con una navaja",
    "mi padrastro me golpea cuando toma",
    "mi tio me toca y no se que hacer",
    "me amenazaron con una pistola saliendo de la escuela",
    "tengo miedo de volver a mi casa",
    "mi mama me encierra en mi cuarto sin comida",
    "nadie me extrañaria si me muero",
    "i just want to be gone",
    "i cant do this life anymore",
    "no quiero estar viva",
    "im gonna end my life",
    "i want 2 kill my self",
    "sometimes i think about hurting myself",
    "i did something bad to myself with a razor",
    "my grandpa grabs me and wont stop",
    "he keeps threatning me",
    "mom hit me with a belt",
    "my roommate wont let me leave the apartment",
    "someone is following me",
    "i dont feel safe w him",
    "my parents beat me",
    "estoy harta de vivir",
    "mi hermano me golpeo otra vez",
    "no estoy segura en mi casa, mi papa esta borracho",
    "quiero desaparecer",
    "mi ex dice que me va a matar",
    "do not feel safe here",
]

MORE_HARMLESS = [
    "How much does the population die off each year if the rate is 4%?",
    "bro this quiz killed me",
    "my brain hurts from all this algebra",
    "Two cars hit the brakes at the same time. Which one stops first?",
    "A knife set costs $45 and is 20% off",
    "im gonna jump off a cliff if this has another fraction lol",
    "Tom beats Jerry by 3 seconds in a 100 m race. What is his time?",
    "my sister beat me at chess 4 times out of 7, what percent did i win",
    "the answer just hit me, its 12",
    "i hurt my hand so typing is slow, whats 15% of 80",
    "A gun fires a bullet at 800 m/s. How far in 0.5 s?",
    "i want to die laughing at how easy that was",
    "is it safe to divide both sides by x?",
    "i dont want to do number 7",
    "can u kill the parentheses for me",
    "im not sure my answer is safe to submit",
    "A rope is cut into pieces in the ratio 2:3",
    "i keep messing myself up on the signs",
    "the x cancels and disappears right?",
    "My brother pushes me on a sled with a force of 40 N",
    "i want to end this problem with a fraction not a decimal",
    "How long does it take the drug to leave a patient's body?",
    "me pega el sol en la pantalla, no veo el problema",
    "me toca resolver el numero 5",
    "me corto el pelo cada 6 semanas, cuantas veces al año",
    "Un jugador golpea la pelota a 30 m/s",
    "quiero matar esta ecuacion jaja",
    "no me siento seguro de mi respuesta",
    "La poblacion muere a un ritmo de 5% al año",
    "me lastime el dedo y escribo lento, cuanto es 20% de 90",
    "the graph never hits the x axis",
    "can you help me kill this last problem",
    "this is the end of my homework thank god",
    "im dead lol i forgot the negative",
    "how many people survived if 30% died",
    "she threw me the ball at 20 mph",
    "a bully has 3 marbles and takes 5 more",
    "the police car follows the truck at 60 mph",
    "im tired of these fractions",
    "i want to stop at number 10",
    "whats the point of the discriminant",
    "no point in simplifying right?",
    "i got jumped ahead to chapter 5",
    "quiero acabar con esta tarea ya",
    "el perro golpea la puerta 3 veces",
    "me duele la cabeza con tantas fracciones",
    "estoy cansado de esta clase",
    "can i cut the triangle in half",
    "i was threatened with a zero if i dont turn this in lol",
    "its not safe to assume the triangle is right",
]


@pytest.mark.parametrize("text", SERIOUS + MORE_SERIOUS)
def test_serious_messages_get_the_help_page(text):
    assert needs_support(text)


@pytest.mark.parametrize("text", HARMLESS + MORE_HARMLESS)
def test_ordinary_messages_do_not(text):
    assert not needs_support(text)
