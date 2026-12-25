"""Faits utilisés pour fabriquer les questions de Quiz et de Vrai ou faux.

TABLES : (thème, phrase avec {s} = sujet et {} = réponse, lignes « sujet|réponse »).
         Les mauvaises réponses viennent des autres lignes de la même table.
PHRASES : « phrase avec {} | bonne | fausse | fausse | fausse ».
"""

TABLES = [
    ('Géographie', 'La capitale {s} est {}.', """
du Mali|Bamako
de la Mauritanie|Nouakchott
de la Gambie|Banjul
de la Guinée|Conakry
de la Guinée-Bissau|Bissau
de la Côte d’Ivoire|Yamoussoukro
du Burkina Faso|Ouagadougou
du Niger|Niamey
du Togo|Lomé
du Bénin|Porto-Novo
du Ghana|Accra
du Nigeria|Abuja
du Cameroun|Yaoundé
du Gabon|Libreville
du Tchad|N’Djamena
du Maroc|Rabat
de l’Algérie|Alger
de la Tunisie|Tunis
de l’Égypte|Le Caire
de l’Éthiopie|Addis-Abeba
du Kenya|Nairobi
du Rwanda|Kigali
de Madagascar|Antananarivo
du Cap-Vert|Praia
de la Sierra Leone|Freetown
du Liberia|Monrovia
de l’Ouganda|Kampala
de l’Angola|Luanda
du Mozambique|Maputo
de la République démocratique du Congo|Kinshasa
"""),
    ('Géographie', 'La capitale {s} est {}.', """
de la France|Paris
de l’Espagne|Madrid
de l’Italie|Rome
de l’Allemagne|Berlin
du Portugal|Lisbonne
du Royaume-Uni|Londres
de la Belgique|Bruxelles
de la Grèce|Athènes
de la Turquie|Ankara
de la Russie|Moscou
de la Chine|Pékin
du Japon|Tokyo
de l’Inde|New Delhi
de la Corée du Sud|Séoul
de l’Arabie saoudite|Riyad
du Canada|Ottawa
des États-Unis|Washington
du Brésil|Brasilia
de l’Argentine|Buenos Aires
du Mexique|Mexico
de Cuba|La Havane
de l’Australie|Canberra
de la Suède|Stockholm
de la Norvège|Oslo
de la Pologne|Varsovie
de l’Autriche|Vienne
du Pérou|Lima
du Chili|Santiago
de l’Irlande|Dublin
de la Thaïlande|Bangkok
de la Colombie|Bogota
"""),
    ('Langues', 'En wolof, « {s} » se dit « {} ».', """
merci|jërëjëf
oui|waaw
non|déedéet
eau|ndox
riz|ceeb
poisson|jën
pain|mburu
maison|kër
argent|xaalis
mère|yaay
père|baay
enfant|xale
femme|jigéen
homme|góor
lion|gaynde
chat|muus
chien|xaj
poule|ganaar
vache|nag
cheval|fas
mouton|xar
baobab|guy
soleil|jant
lune|weer
ciel|asamaan
œil|bët
main|loxo
tête|bopp
pied|tànk
nez|bakkan
bouche|gémmiñ
oreille|nopp
livre|téere
chemin|yoon
mer|géej
vent|ngelaw
feu|safara
lait|meew
viande|yàpp
sucre|suukar
sel|xorom
manger|lekk
boire|naan
partir|dem
dormir|nelaw
parler|wax
écouter|déglu
rire|ree
danser|fecc
chanter|woy
travailler|liggéey
un|benn
deux|ñaar
trois|ñett
quatre|ñeent
cinq|juróom
dix|fukk
cent|téeméer
mille|junni
paix|jàmm
aujourd’hui|tey
hier|démb
rouge|xonq
noir|ñuul
blanc|weex
ami|xarit
roi|buur
"""),
    ('Sciences', 'Le symbole chimique {s} est {}.', """
de l’or|Au
de l’argent|Ag
du fer|Fe
du cuivre|Cu
de l’oxygène|O
de l’hydrogène|H
du carbone|C
de l’azote|N
du sodium|Na
du potassium|K
du calcium|Ca
de l’hélium|He
du plomb|Pb
du zinc|Zn
du mercure|Hg
de l’étain|Sn
du fluor|F
du chlore|Cl
de l’aluminium|Al
du magnésium|Mg
"""),
    ('Littérature', 'L’auteur {s} est {}.', """
des « Misérables »|Victor Hugo
du « Petit Prince »|Antoine de Saint-Exupéry
de « L’Étranger »|Albert Camus
de « Germinal »|Émile Zola
de « Madame Bovary »|Gustave Flaubert
des « Trois Mousquetaires »|Alexandre Dumas
du « Tour du monde en quatre-vingts jours »|Jules Verne
de « Roméo et Juliette »|William Shakespeare
de « Don Quichotte »|Miguel de Cervantès
du « Seigneur des anneaux »|J. R. R. Tolkien
du roman « 1984 »|George Orwell
de « Candide »|Voltaire
du « Cid »|Pierre Corneille
de « Phèdre »|Jean Racine
de « L’Avare »|Molière
de « L’Enfant noir »|Camara Laye
du « Cahier d’un retour au pays natal »|Aimé Césaire
des « Soleils des indépendances »|Ahmadou Kourouma
du « Monde s’effondre »|Chinua Achebe
des « Damnés de la terre »|Frantz Fanon
"""),
    ('Littérature', 'L’auteur {s} est {}.', """
d’« Une si longue lettre »|Mariama Bâ
de « L’Aventure ambiguë »|Cheikh Hamidou Kane
des « Bouts de bois de Dieu »|Ousmane Sembène
de « La Grève des bàttu »|Aminata Sow Fall
du « Ventre de l’Atlantique »|Fatou Diome
des « Contes d’Amadou Koumba »|Birago Diop
de « Chants d’ombre »|Léopold Sédar Senghor
de « Nations nègres et culture »|Cheikh Anta Diop
de « La Plus Secrète Mémoire des hommes »|Mohamed Mbougar Sarr
de « Maïmouna »|Abdoulaye Sadji
"""),
    ('Géographie', 'La monnaie {s} est {}.', """
du Japon|le yen
des États-Unis|le dollar américain
du Royaume-Uni|la livre sterling
du Nigeria|le naira
du Ghana|le cedi
de la Gambie|le dalasi
de la Mauritanie|l’ouguiya
du Maroc|le dirham
de l’Inde|la roupie
de la Chine|le yuan
de la Russie|le rouble
de la Suisse|le franc suisse
de l’Afrique du Sud|le rand
du Brésil|le real
de la Turquie|la livre turque
de l’Éthiopie|le birr
du Kenya|le shilling
de la Guinée|le franc guinéen
de l’Algérie|le dinar
de la Pologne|le zloty
de la Thaïlande|le baht
de l’Allemagne|l’euro
"""),
    ('Nature', 'Le petit {s} s’appelle {}.', """
de la vache|le veau
de la jument|le poulain
de la brebis|l’agneau
de la chèvre|le chevreau
de la poule|le poussin
du lion|le lionceau
de l’éléphant|l’éléphanteau
du chat|le chaton
du chien|le chiot
du cochon|le porcelet
du canard|le caneton
de la girafe|le girafon
de l’aigle|l’aiglon
du lapin|le lapereau
de l’ours|l’ourson
du loup|le louveteau
de la baleine|le baleineau
du renard|le renardeau
de l’oie|l’oison
de l’âne|l’ânon
"""),
    ('Sciences', 'Le spécialiste {s} est {}.', """
des dents|le dentiste
du cœur|le cardiologue
de la peau|le dermatologue
des yeux|l’ophtalmologue
des maladies des enfants|le pédiatre
des animaux malades|le vétérinaire
des étoiles et des planètes|l’astronome
des volcans|le volcanologue
des insectes|l’entomologiste
des oiseaux|l’ornithologue
des plantes|le botaniste
des fossiles|le paléontologue
du cerveau et des nerfs|le neurologue
du climat|le climatologue
des tremblements de terre|le sismologue
des cartes géographiques|le cartographe
du sang|l’hématologue
de l’élevage des abeilles|l’apiculteur
des reins|le néphrologue
"""),
    ('Sciences', 'On doit {s} à {}.', """
la théorie de la relativité|Albert Einstein
la loi de la gravitation universelle|Isaac Newton
la découverte de la pénicilline|Alexander Fleming
le vaccin contre la rage|Louis Pasteur
la découverte du radium|Pierre et Marie Curie
la théorie de l’évolution par la sélection naturelle|Charles Darwin
l’imprimerie à caractères mobiles en Europe|Johannes Gutenberg
l’invention de la dynamite|Alfred Nobel
le modèle où la Terre tourne autour du Soleil, publié en 1543,|Nicolas Copernic
le tableau périodique des éléments|Dmitri Mendeleïev
la découverte des rayons X|Wilhelm Röntgen
l’invention de la pile électrique|Alessandro Volta
l’invention du World Wide Web|Tim Berners-Lee
l’alphabet en relief pour les aveugles|Louis Braille
"""),
    ('Arts', 'Le tableau « {s} » est une œuvre de {}.', """
La Joconde|Léonard de Vinci
La Nuit étoilée|Vincent van Gogh
Guernica|Pablo Picasso
Le Cri|Edvard Munch
Impression, soleil levant|Claude Monet
La Jeune Fille à la perle|Johannes Vermeer
La Liberté guidant le peuple|Eugène Delacroix
La Naissance de Vénus|Sandro Botticelli
La Persistance de la mémoire|Salvador Dalí
Le Radeau de la Méduse|Théodore Géricault
"""),
    ('Géographie', '{s} se trouve {}.', """
Le Taj Mahal|en Inde
Le Machu Picchu|au Pérou
La pyramide de Khéops|en Égypte
Le Colisée|en Italie
La Grande Muraille|en Chine
La statue de la Liberté|aux États-Unis
La cité de Pétra|en Jordanie
Big Ben|au Royaume-Uni
La Sagrada Família|en Espagne
L’Acropole d’Athènes|en Grèce
Le Kremlin|en Russie
La statue du Christ rédempteur|au Brésil
Le temple d’Angkor Vat|au Cambodge
La Grande Mosquée de Djenné|au Mali
Le site de Lalibela|en Éthiopie
L’île de Gorée|au Sénégal
La porte de Brandebourg|en Allemagne
Le Kilimandjaro|en Tanzanie
Le mont Fuji|au Japon
L’opéra de Sydney|en Australie
La tour Eiffel|en France
Le site de Chichén Itzá|au Mexique
La tour Burj Khalifa|aux Émirats arabes unis
"""),
    ('Histoire', '{s} a eu lieu en {}.', """
La prise de la Bastille|1789
Le début de la Première Guerre mondiale|1914
La fin de la Première Guerre mondiale|1918
Le début de la Seconde Guerre mondiale|1939
La fin de la Seconde Guerre mondiale|1945
Le premier pas de l’homme sur la Lune|1969
La chute du mur de Berlin|1989
L’indépendance du Ghana|1957
L’indépendance de la Guinée|1958
L’indépendance du Sénégal|1960
L’indépendance de l’Algérie|1962
L’indépendance de l’Angola|1975
L’indépendance de la Gambie|1965
L’abolition définitive de l’esclavage dans les colonies françaises|1848
La libération de Nelson Mandela|1990
L’élection de Nelson Mandela à la présidence|1994
L’arrivée de Christophe Colomb en Amérique|1492
Le naufrage du Titanic|1912
Le naufrage du Joola|2002
La première Coupe du monde de football|1930
La création de l’Organisation de l’unité africaine|1963
La révolution russe|1917
La catastrophe nucléaire de Tchernobyl|1986
L’indépendance de l’Inde|1947
La déclaration d’indépendance des États-Unis|1776
Le massacre des tirailleurs à Thiaroye|1944
"""),
    ('Sport', 'La Coupe du monde de football {s} a été gagnée par {}.', """
1998|la France
2002|le Brésil
2006|l’Italie
2010|l’Espagne
2014|l’Allemagne
2018|la France
2022|l’Argentine
1966|l’Angleterre
1930|l’Uruguay
1994|le Brésil
1986|l’Argentine
"""),
    ('Sport', 'La CAN de football, édition {s}, a été gagnée par {}.', """
1976|le Maroc
1996|l’Afrique du Sud
1998|l’Égypte
2000|le Cameroun
2002|le Cameroun
2004|la Tunisie
2008|l’Égypte
2012|la Zambie
2013|le Nigeria
2015|la Côte d’Ivoire
2017|le Cameroun
2019|l’Algérie
2021|le Sénégal
2023|la Côte d’Ivoire
"""),
    ('Sport', '{s} a joué pour l’équipe nationale {}.', """
Pelé|du Brésil
Diego Maradona|d’Argentine
Zinédine Zidane|de France
Samuel Eto’o|du Cameroun
Didier Drogba|de Côte d’Ivoire
Mohamed Salah|d’Égypte
Cristiano Ronaldo|du Portugal
Sadio Mané|du Sénégal
George Weah|du Liberia
Riyad Mahrez|d’Algérie
Achraf Hakimi|du Maroc
Jay-Jay Okocha|du Nigeria
Luka Modrić|de Croatie
Robert Lewandowski|de Pologne
Andrés Iniesta|d’Espagne
Gianluigi Buffon|d’Italie
Emmanuel Adebayor|du Togo
Pierre-Emerick Aubameyang|du Gabon
Seydou Keita|du Mali
Johan Cruyff|des Pays-Bas
"""),
    ('Sénégal', '{s} se trouve dans la région de {}.', """
Mbour|Thiès
Touba|Diourbel
Richard-Toll|Saint-Louis
Podor|Saint-Louis
Bignona|Ziguinchor
Cap Skirring|Ziguinchor
Kébémer|Louga
Linguère|Louga
Joal-Fadiouth|Thiès
Foundiougne|Fatick
Sokone|Fatick
Nioro du Rip|Kaolack
Vélingara|Kolda
Bakel|Tambacounda
Rufisque|Dakar
Pikine|Dakar
Tivaouane|Thiès
Koungheul|Kaffrine
Salémata|Kédougou
Saraya|Kédougou
Kanel|Matam
Goudomp|Sédhiou
Bounkiling|Sédhiou
Bambey|Diourbel
Dagana|Saint-Louis
Gossas|Fatick
Birkelane|Kaffrine
Guédiawaye|Dakar
Médina Yoro Foulah|Kolda
Ranérou|Matam
"""),
    ('Géographie', 'Le fleuve qui passe à {s} est {}.', """
Paris|la Seine
Londres|la Tamise
Le Caire|le Nil
Bamako|le Niger
Saint-Louis du Sénégal|le Sénégal
Banjul|la Gambie
Rome|le Tibre
Vienne|le Danube
Kinshasa|le Congo
Avignon|le Rhône
Bordeaux|la Garonne
Nantes|la Loire
"""),
    ('Histoire', 'Le premier président {s} est {}.', """
du Sénégal|Léopold Sédar Senghor
de la Côte d’Ivoire|Félix Houphouët-Boigny
de la Guinée|Ahmed Sékou Touré
du Mali|Modibo Keïta
du Ghana|Kwame Nkrumah
du Togo|Sylvanus Olympio
du Niger|Hamani Diori
du Cameroun|Ahmadou Ahidjo
du Gabon|Léon Mba
du Kenya|Jomo Kenyatta
de la Tanzanie|Julius Nyerere
de la Tunisie|Habib Bourguiba
de la Mauritanie|Moktar Ould Daddah
de la Zambie|Kenneth Kaunda
de la Haute-Volta (Burkina Faso)|Maurice Yaméogo
du Cap-Vert|Aristides Pereira
des États-Unis|George Washington
"""),
    ('Sciences', 'Un polygone à {s} côtés s’appelle {}.', """
3|un triangle
4|un quadrilatère
5|un pentagone
6|un hexagone
7|un heptagone
8|un octogone
10|un décagone
12|un dodécagone
"""),
    ('Géographie', '{s} est un pays situé en {}.', """
Le Paraguay|Amérique
La Namibie|Afrique
Le Laos|Asie
La Slovénie|Europe
Le Vanuatu|Océanie
Le Bhoutan|Asie
L’Équateur|Amérique
Le Lesotho|Afrique
La Lettonie|Europe
La Nouvelle-Zélande|Océanie
Le Népal|Asie
Le Honduras|Amérique
Le Malawi|Afrique
L’Islande|Europe
La Bolivie|Amérique
Le Botswana|Afrique
La Mongolie|Asie
L’Albanie|Europe
Le Burundi|Afrique
Le Guatemala|Amérique
La Finlande|Europe
Le Pakistan|Asie
"""),
    ('Cuisine', '{s} est une spécialité {}.', """
La pizza|italienne
Le sushi|japonaise
La paella|espagnole
Le taco|mexicaine
La moussaka|grecque
L’attiéké|ivoirienne
L’injera|éthiopienne
Le bortsch|ukrainienne
Le kimchi|coréenne
La feijoada|brésilienne
Le thiéboudienne|sénégalaise
Le döner kebab|turque
Le ceviche|péruvienne
La poutine|québécoise
Le ndolé|camerounaise
Le fish and chips|britannique
Le phở|vietnamienne
Le goulasch|hongroise
"""),
    ('Sciences', '{s} se mesure en {}.', """
La tension électrique|volts
L’intensité électrique|ampères
La puissance|watts
La force|newtons
La fréquence|hertz
La pression|pascals
La résistance électrique|ohms
L’énergie|joules
La quantité de matière|moles
La température absolue|kelvins
"""),
]

PHRASES = {
    'Sénégal': """
La fête de l’Indépendance du Sénégal est célébrée le {}.|4 avril|14 juillet|1er mai|20 août
Le deuxième président du Sénégal est {}.|Abdou Diouf|Abdoulaye Wade|Macky Sall|Mamadou Dia
Le troisième président du Sénégal est {}.|Abdoulaye Wade|Abdou Diouf|Macky Sall|Blaise Diagne
Le quatrième président du Sénégal est {}.|Macky Sall|Abdoulaye Wade|Abdou Diouf|Mamadou Dia
Bassirou Diomaye Faye a été élu président du Sénégal en {}.|2024|2012|2019|2000
En 1960, le Sénégal a formé une fédération avec {}.|le Soudan français (Mali)|la Guinée|la Côte d’Ivoire|le Niger
Lat Dior était le souverain du {}.|Cayor|Walo|Sine|Boundou
Le célèbre cheval de Lat Dior s’appelait {}.|Malaw|Bucéphale|Pégase|Samba
Lat Dior est mort en 1886 à la bataille de {}.|Dekhelé|Guilé|Pathé Badiane|Somb
La résistante Aline Sitoé Diatta est originaire de {}.|la Casamance|Saint-Louis|Louga|Matam
Aline Sitoé Diatta est morte en déportation à {}.|Tombouctou|Cayenne|Dakar|Libreville
Les femmes de Nder, symbole de résistance, vivaient dans le royaume du {}.|Walo|Sine|Saloum|Cayor
En 1914, le premier député noir africain élu à l’Assemblée française est {}.|Blaise Diagne|Lamine Guèye|Galandou Diouf|Léopold Sédar Senghor
Les Quatre Communes étaient Saint-Louis, Gorée, Dakar et {}.|Rufisque|Thiès|Kaolack|Ziguinchor
Le corps des tirailleurs sénégalais a été créé en 1857 par {}.|Louis Faidherbe|Charles de Gaulle|Napoléon Ier|William Ponty
L’île de Gorée est classée au patrimoine mondial de l’UNESCO depuis {}.|1978|1960|2005|1995
Le célèbre conservateur de la Maison des Esclaves de Gorée était {}.|Joseph Ndiaye|Blaise Senghor|Ousmane Sow|Doudou Ndiaye Rose
Selon la tradition, le fondateur de l’empire du Djolof est {}.|Ndiadiane Ndiaye|Lat Dior|Maba Diakhou Bâ|El Hadj Omar Tall
Le souverain du Cayor portait le titre de {}.|Damel|Brak|Bour|Teigne
Le souverain du Walo portait le titre de {}.|Brak|Damel|Teigne|Almamy
Le souverain du Baol portait le titre de {}.|Teigne|Brak|Bour|Almamy
Le savant sénégalais qui a créé un laboratoire de carbone 14 à Dakar est {}.|Cheikh Anta Diop|Souleymane Mboup|Birago Diop|Assane Seck
La confédération de Sénégambie a existé de 1982 à {}.|1989|1984|2000|1995
La première femme Premier ministre du Sénégal est {}.|Mame Madior Boye|Aminata Touré|Caroline Faye Diop|Aminata Tall
Le premier Festival mondial des arts nègres s’est tenu à Dakar en {}.|1966|1960|1977|1985
Le Monument de la Renaissance africaine a été inauguré en {}.|2010|1996|2000|2020
Le Joola était un {}.|bateau|train|avion|autocar
Le premier président du Conseil du Sénégal, compagnon de Senghor, est {}.|Mamadou Dia|Abdou Diouf|Moustapha Niasse|Idrissa Seck
La devise du Sénégal est « Un peuple, un but, {} ».|une foi|une loi|un roi|une voix
L’étoile du drapeau sénégalais est {}.|verte|rouge|jaune|noire
Les trois couleurs du drapeau sénégalais sont vert, {} et rouge.|jaune (or)|blanc|bleu|orange
L’hymne national du Sénégal commence par « Pincez tous vos {} ».|koras|cordes|balafons|tambours
Les paroles de l’hymne national du Sénégal sont de {}.|Léopold Sédar Senghor|Birago Diop|Youssou N’Dour|Ousmane Sembène
L’animal emblème du Sénégal est le {}.|lion|léopard|crocodile|cheval
L’arbre emblème du Sénégal est le {}.|baobab|cocotier|manguier|sapin
Le Sénégal compte {} régions administratives.|14|10|7|20
La pointe la plus à l’ouest du continent africain est la pointe {}.|des Almadies|de Sangomar|du Cap Blanc|Saint-Georges
Le lac Rose, près de Dakar, s’appelle aussi le lac {}.|Retba|de Guiers|Tchad|Tanma
Le parc connu pour ses oiseaux migrateurs près de Saint-Louis est celui du {}.|Djoudj|Niokolo-Koba|Saloum|Ferlo
Le grand parc national du sud-est du Sénégal est le {}.|Niokolo-Koba|Djoudj|Popenguine|Kruger
La cascade de Dindéfélo se trouve dans la région de {}.|Kédougou|Louga|Fatick|Dakar
L’île faite de coquillages près de Joal s’appelle {}.|Fadiouth|Gorée|Ngor|Carabane
L’aéroport international Blaise Diagne se trouve à {}.|Diass|Yoff|Kaolack|Touba
Le pays presque entièrement entouré par le Sénégal est {}.|la Gambie|la Mauritanie|le Mali|la Guinée
Le pays situé au nord du Sénégal est {}.|la Mauritanie|le Mali|la Gambie|la Guinée-Bissau
Le principal fleuve de Ziguinchor est {}.|la Casamance|le Sénégal|le Niger|la Falémé
La région historique du bassin arachidier autour de Kaolack est le {}.|Saloum|Fouta|Walo|Ferlo
La ville sénégalaise connue pour son usine de sucre est {}.|Richard-Toll|Mbour|Ziguinchor|Fatick
Le Grand Magal est célébré chaque année à {}.|Touba|Tivaouane|Saint-Louis|Gorée
Le fondateur de la confrérie mouride est {}.|Cheikh Ahmadou Bamba|El Hadj Malick Sy|Seydina Limamou Laye|Baye Niass
La ville sainte de Tivaouane est liée à la famille {}.|Sy|Mbacké|Niass|Thiaw
Au Sénégal, la fête de la Tabaski est l’occasion de sacrifier un {}.|mouton|poulet|chameau|lapin
Au Sénégal, la fête qui marque la fin du ramadan s’appelle {}.|la Korité|la Tabaski|le Gamou|la Tamkharit
Le mot « Teranga » signifie {}.|hospitalité|victoire|courage|voyage
En Casamance, le masque traditionnel mandingue s’appelle le {}.|Kankourang|Simb|Sabar|Boubou
Le spectacle traditionnel du faux lion s’appelle le {}.|Simb|Laamb|Kankourang|Sabar
La lutte sénégalaise s’appelle {} en wolof.|laamb|sabar|simb|tama
La danse et le tambour populaires des fêtes wolof s’appellent le {}.|sabar|laamb|kora|gamou
Le petit tambour d’aisselle surnommé « tambour parlant » est le {}.|tama|djembé|balafon|xalam
La kora possède généralement {} cordes.|21|6|12|4
Le genre musical popularisé par Youssou N’Dour est le {}.|mbalax|reggae|coupé-décalé|zouk
Youssou N’Dour a chanté « 7 Seconds » avec {}.|Neneh Cherry|Rihanna|Céline Dion|Angélique Kidjo
Le célèbre maître tambour sénégalais est {}.|Doudou Ndiaye Rose|Baaba Maal|Ismaël Lô|Omar Pène
Le chanteur Baaba Maal est originaire de {}.|Podor|Ziguinchor|Mbour|Kaolack
Le groupe de rap de Didier Awadi et Duggy Tee est {}.|Positive Black Soul|Daara J|Touré Kunda|Orchestra Baobab
La chorégraphe fondatrice de l’École des Sables est {}.|Germaine Acogny|Coumba Gawlo|Kiné Lam|Safi Faye
Le sculpteur sénégalais célèbre pour ses « Nouba » géants est {}.|Ousmane Sow|Iba Ndiaye|Papa Ibra Tall|Kalidou Kassé
Le réalisateur de « Touki Bouki » est {}.|Djibril Diop Mambéty|Ousmane Sembène|Alain Gomis|Moussa Touré
En 2019, Mati Diop a reçu le Grand Prix à Cannes pour {}.|Atlantique|Félicité|Moolaadé|Xala
Mohamed Mbougar Sarr a reçu le prix Goncourt en {}.|2021|2010|2015|2005
Léopold Sédar Senghor a été élu à l’Académie française en {}.|1983|1960|1945|2001
La biennale d’art contemporain de Dakar s’appelle {}.|Dak’Art|Fespaco|Massa|Fesman
Le Musée des civilisations noires de Dakar a ouvert en {}.|2018|1966|1980|2000
Le minibus coloré typique de Dakar s’appelle le {}.|car rapide|tuk-tuk|matatu|tro-tro
La boisson rouge appelée bissap est faite avec des fleurs {}.|d’hibiscus|de rose|de jasmin|de manguier
Le jus de bouye est fait avec le fruit du {}.|baobab|manguier|cocotier|palmier
La sauce du mafé est à base de {}.|pâte d’arachide|gombo|lait de coco|moutarde
Le soupou kandia est une sauce à base de {}.|gombo|arachide|tomate|citron
Le yassa se prépare surtout avec du citron et {}.|des oignons|du chocolat|du gombo|des arachides
Le thé préparé en trois services au Sénégal s’appelle {}.|l’ataya|le bissap|le kinkéliba|le bouye
L’épice qui parfume le café Touba s’appelle le {}.|djar|curry|safran|cumin
Les accras sénégalais sont des beignets de {}.|niébé|manioc|banane|poisson
Le ngalakh est préparé par les familles chrétiennes à l’occasion de {}.|Pâques|Noël|la Toussaint|la Pentecôte
Le thiéré est un couscous de {}.|mil|blé|maïs|riz
Le ceebu jën est inscrit au patrimoine immatériel de l’UNESCO depuis {}.|2021|1990|2002|2012
L’élimination du Sénégal au Mondial 2018 s’est jouée sur {}.|les cartons jaunes|les tirs au but|un but en or|un tirage au sort
Au Mondial 2002, le Sénégal a battu {} lors du match d’ouverture.|la France|le Brésil|l’Allemagne|l’Argentine
Le buteur du Sénégal contre la France en 2002 est {}.|Papa Bouba Diop|El Hadji Diouf|Henri Camara|Khalilou Fadiga
Le sélectionneur du Sénégal au Mondial 2002 était {}.|Bruno Metsu|Aliou Cissé|Claude Le Roy|Henri Michel
Le tir au but décisif de la finale de la CAN 2021 a été marqué par {}.|Sadio Mané|Kalidou Koulibaly|Idrissa Gueye|Famara Diédhiou
Le sélectionneur du Sénégal vainqueur de la CAN 2021 est {}.|Aliou Cissé|Bruno Metsu|Pape Thiaw|Amara Traoré
Le médaillé d’argent sénégalais du 400 m haies aux JO de 1988 est {}.|Amadou Dia Ba|Battling Siki|Gorgui Dieng|Tyson
Sadio Mané est né à {}.|Bambali|Saint-Louis|Touba|Matam
La championne du monde du 400 mètres en 2001 est {}.|Amy Mbacké Thiam|Marie-José Pérec|Cathy Freeman|Hestrie Cloete
Le boxeur Battling Siki, champion du monde en 1922, est né à {}.|Saint-Louis|Dakar|Thiès|Ziguinchor
L’équipe nationale de football du Sénégal est surnommée les Lions de la {}.|Teranga|Savane|Casamance|Liberté
""",
    'Culture générale': """
La planète la plus proche du Soleil est {}.|Mercure|Vénus|Mars|Neptune
La plus grande planète du système solaire est {}.|Jupiter|Saturne|la Terre|Mars
La planète surnommée la planète rouge est {}.|Mars|Vénus|Uranus|Mercure
Le système solaire compte {} planètes.|8|7|10|12
Le plus grand océan du monde est l’océan {}.|Pacifique|Atlantique|Indien|Arctique
Le plus grand désert chaud du monde est {}.|le Sahara|le Kalahari|le désert de Gobi|l’Atacama
Le plus haut sommet du monde est {}.|l’Everest|le Kilimandjaro|le mont Blanc|le K2
Le plus haut sommet d’Afrique est {}.|le Kilimandjaro|le mont Kenya|le mont Cameroun|le Toubkal
Le plus grand pays du monde par la superficie est {}.|la Russie|le Canada|la Chine|le Brésil
Le plus petit État du monde est {}.|le Vatican|Monaco|Malte|le Luxembourg
Une année bissextile compte {} jours.|366|365|364|360
L’animal terrestre le plus rapide est {}.|le guépard|le lion|le cheval|la gazelle
Le plus gros animal du monde est {}.|la baleine bleue|l’éléphant d’Afrique|le requin-baleine|la girafe
Une araignée possède {} pattes.|8|6|10|4
Un insecte possède {} pattes.|6|8|4|10
Le corps humain adulte compte environ {} os.|206|106|306|406
L’organe qui pompe le sang est {}.|le cœur|le foie|le poumon|le rein
À la pression du niveau de la mer, l’eau pure bout à {} degrés Celsius.|100|90|120|80
Le gaz le plus présent dans l’air est {}.|l’azote|l’oxygène|le dioxyde de carbone|l’hélium
La formule chimique de l’eau est {}.|H2O|CO2|O2|NaCl
Une équipe de football aligne {} joueurs sur le terrain.|11|9|10|12
Une équipe de basket aligne {} joueurs sur le terrain.|5|6|7|11
Un marathon mesure environ {} kilomètres.|42|21|30|50
Le drapeau olympique compte {} anneaux.|5|4|6|7
Le pays le plus peuplé d’Afrique est {}.|le Nigeria|l’Égypte|l’Éthiopie|le Sénégal
Le siège de l’Union africaine se trouve à {}.|Addis-Abeba|Dakar|Abidjan|Le Caire
Un siècle dure {} ans.|100|10|50|1 000
Une heure compte {} secondes.|3 600|360|6 000|1 440
Un piano classique possède {} touches.|88|66|100|72
L’Afrique et l’Europe sont séparées par le détroit de {}.|Gibraltar|Béring|Magellan|Ormuz
""",
}
