"""Dados de exemplo usados pela migração 0002_seed_data.

O prefixo "_" faz o Django ignorar este módulo ao procurar migrações.

Regras:
- determinístico: random.Random com semente fixa e datas fixas (nunca now());
- idempotente: get_or_create por chave natural, sem sobrescrever o que existe;
- nada aqui depende do estado do banco para sortear valores.
"""

import random
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

SEED = 42
ORDERS_START = datetime(2025, 6, 1, 9, 0, tzinfo=timezone.utc)

# (nome, país, ano de fundação, ativo)
LABELS = [
    ("Aurora Records", "Brasil", 1998, True),
    ("Iron Anvil Music", "Reino Unido", 1984, True),
    ("Blue Harbor", "Estados Unidos", 1961, True),
    ("Neon Circuit", "Alemanha", 2009, True),
    ("Vinil Antigo", "Portugal", 1972, False),
    ("Northern Light", "Suécia", 2019, True),  # sem artistas nem álbuns
]

# (slug, nome, slug do pai) - os pais vêm antes dos filhos
GENRES = [
    ("rock", "Rock", None),
    ("heavy-metal", "Heavy Metal", "rock"),
    ("thrash-metal", "Thrash Metal", "heavy-metal"),
    ("death-metal", "Death Metal", "heavy-metal"),
    ("progressive-rock", "Progressive", "rock"),
    ("punk", "Punk", "rock"),
    ("electronic", "Electronic", None),
    ("house", "House", "electronic"),
    ("progressive-electronic", "Progressive", "electronic"),
    ("jazz", "Jazz", None),
    ("bebop", "Bebop", "jazz"),
    ("mpb", "MPB", None),
]

TAGS = [
    ("classico", "Clássico"),
    ("ao-vivo", "Ao Vivo"),
    ("instrumental", "Instrumental"),
    ("conceitual", "Conceitual"),
    ("independente", "Independente"),
    ("remasterizado", "Remasterizado"),
    ("edicao-limitada", "Edição Limitada"),
    ("estreia", "Estreia"),
    ("cult", "Cult"),
    ("dancante", "Dançante"),
]

# (nome, país, formado em, selo, ativo)
ARTISTS = [
    ("Cinza Vulcânica", "Brasil", 1991, "Aurora Records", True),
    ("Iron Meridian", "Reino Unido", 1983, "Iron Anvil Music", True),
    ("Grave Tide", "Suécia", 1996, "Iron Anvil Music", True),
    ("The Paper Satellites", "Reino Unido", 1971, "Vinil Antigo", False),
    ("Rust Alley Kids", "Estados Unidos", 1977, None, False),
    ("Lumen Drift", "Alemanha", 2012, "Neon Circuit", True),
    ("Marina Solaris", "Brasil", 2015, "Aurora Records", True),
    ("Quarteto Maré Alta", "Brasil", 1964, "Aurora Records", True),
    ("The Harbor Five", "Estados Unidos", 1955, "Blue Harbor", False),
    ("Nadia Verano", "Argentina", 2008, "Blue Harbor", True),
    ("Static Orchard", "Canadá", 2003, None, True),
    ("Kosmo Vector", "França", None, "Neon Circuit", True),
    ("Os Ferrugem", "Brasil", 2019, None, True),
    ("Hollow Crown", "Noruega", 2001, "Iron Anvil Music", True),
    ("Silent Debut", "Portugal", None, None, True),  # sem selo, perfil e álbum
]

# artista: (membros, website, bio, metadata)
# Os Ferrugem, Kosmo Vector e Silent Debut ficam sem perfil.
PROFILES = {
    "Cinza Vulcânica": (4, "https://cinzavulcanica.example.com", "Thrash do ABC paulista.",
                        {"origin_city": "Santo André", "instruments": ["guitarra", "baixo", "bateria"],
                         "social": {"instagram": "@cinzavulcanica"}, "awards": 2}),
    "Iron Meridian": (5, "https://ironmeridian.example.com", "Veteranos do heavy metal britânico.",
                      {"origin_city": "Sheffield", "instruments": ["guitarra", "baixo", "bateria", "teclado"],
                       "social": {"instagram": "@ironmeridian"}, "awards": 6}),
    "Grave Tide": (4, "", "Death metal melódico de Gotemburgo.",
                   {"origin_city": "Gotemburgo", "awards": 0}),
    "The Paper Satellites": (5, "", "Suítes longas e capas desenhadas à mão.",
                             {"origin_city": "Canterbury", "instruments": ["teclado", "flauta", "guitarra"],
                              "awards": 3}),
    "Rust Alley Kids": (3, "", "", {"origin_city": "Detroit"}),
    "Lumen Drift": (2, "https://lumendrift.example.com", "Duo de sintetizadores modulares.",
                    {"origin_city": "Berlim", "instruments": ["sintetizador"],
                     "social": {"instagram": "@lumendrift", "bandcamp": "lumendrift"}, "awards": 1}),
    "Marina Solaris": (1, "https://marinasolaris.example.com", "DJ e produtora de Recife.",
                       {"origin_city": "Recife", "instruments": ["sintetizador", "voz"],
                        "social": {"instagram": "@marinasolaris"}, "awards": 4}),
    "Quarteto Maré Alta": (4, "", "Vozes e violões do litoral.",
                           {"origin_city": "Salvador", "instruments": ["violão", "percussão", "voz"],
                            "awards": 9}),
    "The Harbor Five": (5, "", "Quinteto de bebop dos clubes do porto.",
                        {"origin_city": "Nova York", "instruments": ["sax", "trompete", "piano"]}),
    "Nadia Verano": (1, "https://nadiaverano.example.com", "",
                     {"origin_city": "Rosário", "instruments": ["piano"], "awards": 2}),
    "Static Orchard": (4, "", "Rock independente de Halifax.", {}),
    "Hollow Crown": (6, "https://hollowcrown.example.com", "Metal atmosférico norueguês.",
                     {"origin_city": "Bergen", "instruments": ["guitarra", "bateria", "órgão"],
                      "social": {"instagram": "@hollowcrown"}, "awards": 1}),
}

USE_ARTIST_LABEL = object()

# (artista, título, ano, data de lançamento, formato, preço, estoque, gêneros, tags, selo)
ALBUMS = [
    ("Cinza Vulcânica", "Chão de Brasa", 1993, date(1993, 3, 12), "vinyl", "189.90", 4,
     ["thrash-metal"], ["classico", "edicao-limitada"], USE_ARTIST_LABEL),
    ("Cinza Vulcânica", "Chão de Brasa", 1993, date(1993, 3, 12), "cd", "49.90", 25,
     ["thrash-metal"], ["classico", "remasterizado"], USE_ARTIST_LABEL),
    ("Cinza Vulcânica", "Protocolo Ruína", 2001, date(2001, 8, 20), "cd", "54.90", 0,
     ["thrash-metal", "death-metal"], ["conceitual"], USE_ARTIST_LABEL),
    ("Iron Meridian", "Steel Horizon", 1985, date(1985, 5, 3), "vinyl", "210.00", 3,
     ["heavy-metal"], ["classico", "cult"], USE_ARTIST_LABEL),
    ("Iron Meridian", "Crown of Rivets", 1988, date(1988, 10, 17), "cd", "59.90", 12,
     ["heavy-metal", "thrash-metal"], ["classico", "remasterizado"], USE_ARTIST_LABEL),
    ("Iron Meridian", "Meridian Live", 1992, date(1992, 2, 1), "digital", "29.90", 500,
     ["heavy-metal"], ["ao-vivo"], USE_ARTIST_LABEL),
    ("Grave Tide", "Beneath the Undertow", 1998, date(1998, 11, 9), "cd", "52.00", 7,
     ["death-metal"], ["cult", "estreia"], USE_ARTIST_LABEL),
    ("Grave Tide", "Salt and Marrow", 2010, date(2010, 4, 26), "digital", "24.90", 500,
     ["death-metal", "heavy-metal"], ["conceitual"], USE_ARTIST_LABEL),
    ("The Paper Satellites", "Orbit of Small Things", 1973, date(1973, 6, 8), "vinyl", "349.90", 1,
     ["progressive-rock"], ["classico", "cult", "edicao-limitada"], USE_ARTIST_LABEL),
    ("The Paper Satellites", "The Cartographer's Dream", 1975, date(1975, 9, 30), "vinyl", "279.00", 0,
     ["progressive-rock", "rock"], ["classico", "conceitual"], USE_ARTIST_LABEL),
    ("The Paper Satellites", "The Cartographer's Dream", 1975, None, "digital", "34.90", 500,
     ["progressive-rock"], ["conceitual", "remasterizado"], USE_ARTIST_LABEL),
    ("Rust Alley Kids", "No Exit, No Refund", 1978, date(1978, 1, 21), "vinyl", "159.90", 6,
     ["punk"], ["estreia", "cult", "independente"], USE_ARTIST_LABEL),
    ("Rust Alley Kids", "Basement Tapes Vol. 1", 1979, None, "cd", "39.90", 0,
     ["punk"], ["independente"], None),
    ("Lumen Drift", "Phase Garden", 2014, date(2014, 3, 14), "digital", "19.90", 500,
     ["progressive-electronic"], ["instrumental", "estreia"], USE_ARTIST_LABEL),
    ("Lumen Drift", "Tidal Memory", 2019, date(2019, 7, 5), "vinyl", "229.90", 9,
     ["progressive-electronic", "electronic"], ["instrumental", "conceitual", "edicao-limitada"],
     USE_ARTIST_LABEL),
    ("Marina Solaris", "Sol de Meia-Noite", 2018, date(2018, 12, 7), "digital", "17.90", 500,
     ["house"], ["dancante", "estreia", "independente"], USE_ARTIST_LABEL),
    ("Marina Solaris", "Pista Aberta", 2023, date(2023, 1, 20), "cd", "44.90", 30,
     ["house", "electronic"], ["dancante"], USE_ARTIST_LABEL),
    ("Quarteto Maré Alta", "Canções do Cais", 1967, date(1967, 2, 15), "vinyl", "420.00", 2,
     ["mpb"], ["classico", "estreia", "cult"], USE_ARTIST_LABEL),
    ("Quarteto Maré Alta", "Janela Azul", 1974, date(1974, 11, 2), "cd", "39.90", 18,
     ["mpb", "jazz"], ["classico", "remasterizado"], USE_ARTIST_LABEL),
    ("The Harbor Five", "After Hours at Pier 9", 1958, date(1958, 4, 11), "vinyl", "389.00", 0,
     ["bebop"], ["classico", "ao-vivo", "instrumental"], USE_ARTIST_LABEL),
    ("The Harbor Five", "Uptown Changes", 1961, date(1961, 9, 25), "cd", "47.50", 11,
     ["bebop", "jazz"], ["instrumental", "remasterizado"], USE_ARTIST_LABEL),
    ("Nadia Verano", "Otoño en Clave", 2012, date(2012, 5, 18), "cd", "42.00", 14,
     ["jazz"], ["instrumental"], USE_ARTIST_LABEL),
    ("Nadia Verano", "Río Nocturno", 2021, date(2021, 10, 8), "digital", "22.90", 500,
     ["jazz"], ["instrumental", "conceitual"], USE_ARTIST_LABEL),
    ("Static Orchard", "Windfall", 2006, date(2006, 8, 11), "cd", "36.90", 22,
     ["rock"], ["independente", "estreia"], USE_ARTIST_LABEL),
    ("Static Orchard", "Concrete Bloom", 2016, date(2016, 3, 4), "vinyl", "174.90", 5,
     ["rock", "progressive-rock"], ["independente"], USE_ARTIST_LABEL),
    ("Kosmo Vector", "Vector Zero", 2017, date(2017, 6, 30), "digital", "9.90", 500,
     ["electronic", "house"], [], None),
    ("Os Ferrugem", "Barulho de Garagem", 2022, date(2022, 9, 16), "cd", "29.90", 40,
     ["punk", "rock"], ["independente", "estreia"], USE_ARTIST_LABEL),
    ("Hollow Crown", "Ashen Throne", 2004, date(2004, 1, 30), "cd", "57.90", 8,
     ["heavy-metal", "death-metal"], ["conceitual", "cult"], USE_ARTIST_LABEL),
    ("Hollow Crown", "Winter Liturgy", 2024, date(2024, 11, 22), "vinyl", "199.90", 15,
     ["death-metal"], ["edicao-limitada", "conceitual"], USE_ARTIST_LABEL),
    # Pré-venda: sem data, faixas, gêneros, tags, reviews nem vendas.
    ("Quarteto Maré Alta", "Sessões Perdidas", 2026, None, "digital", "27.90", 0,
     [], [], USE_ARTIST_LABEL),
]

ALBUMS_WITHOUT_TRACKS = {"Sessões Perdidas"}
ALBUMS_WITHOUT_REVIEWS = {
    "Sessões Perdidas", "Basement Tapes Vol. 1", "Vector Zero", "Barulho de Garagem", "Meridian Live",
}
ALBUMS_WITHOUT_SALES = {"Sessões Perdidas", "Basement Tapes Vol. 1", "Uptown Changes"}

TITLE_WORDS_PT = (
    ["Noite", "Rua", "Maré", "Vento", "Cidade", "Estrada", "Chuva", "Janela", "Sombra", "Manhã"],
    ["de Vidro", "sem Fim", "do Norte", "em Chamas", "Azul", "de Ferro", "de Papel", "Distante"],
)
TITLE_WORDS_EN = (
    ["Midnight", "Iron", "Paper", "Silver", "Broken", "Neon", "Salt", "Velvet", "Hollow", "Distant"],
    ["Horizon", "River", "Signal", "Garden", "Machine", "Harbor", "Echo", "Winter", "Mirror", "Tide"],
)

# (nome, descrição, gêneros de origem, quantidade de faixas)
PLAYLISTS = [
    ("Aquecimento Metal", "Para começar o treino.",
     {"heavy-metal", "thrash-metal", "death-metal"}, 12),
    ("Jazz para Chuva", "Fim de tarde.", {"jazz", "bebop"}, 8),
    ("Foco Instrumental", "Sem letra, sem distração.",
     {"electronic", "house", "progressive-electronic"}, 10),
    ("Raízes e Cais", "", {"mpb"}, 7),
    ("Mistura Total", "Um pouco de tudo.", None, 15),
    ("Rascunho", "Playlist ainda sem faixas.", set(), 0),
]

# (nome, cidade, país, VIP) - os 4 últimos nunca fazem pedidos
CUSTOMERS = [
    ("Ana Beatriz Lima", "São Paulo", "Brasil", True),
    ("Bruno Carvalho", "Rio de Janeiro", "Brasil", False),
    ("Camila Nogueira", "São Paulo", "Brasil", False),
    ("Diego Fernandes", "Curitiba", "Brasil", False),
    ("Eduarda Martins", "Recife", "Brasil", True),
    ("Felipe Rocha", "São Paulo", "Brasil", False),
    ("Gabriela Souza", "Belo Horizonte", "Brasil", False),
    ("Henrique Alves", "Porto Alegre", "Brasil", False),
    ("Inês Carvalhal", "Lisboa", "Portugal", True),
    ("João Pimentel", "Porto", "Portugal", False),
    ("Lucía Herrera", "Buenos Aires", "Argentina", False),
    ("Mateo Silva", "Montevidéu", "Uruguai", False),
    ("Olivia Bennett", "Londres", "Reino Unido", True),
    ("Noah Keller", "Berlim", "Alemanha", False),
    ("Priya Raman", "Toronto", "Canadá", False),
    ("Rafael Teixeira", "Rio de Janeiro", "Brasil", False),
    ("Sofia Andrade", "Salvador", "Brasil", False),
    ("Thiago Moreira", "São Paulo", "Brasil", False),
    ("Valentina Cruz", "Santiago", "Chile", True),
    ("William Dantas", "Fortaleza", "Brasil", False),
]
CUSTOMERS_WITHOUT_ORDERS = 4
CUSTOMERS_WITHOUT_REVIEWS = 2

COUPONS = {"BEMVINDO10": Decimal("0.10"), "VINIL20": Decimal("0.20"), "NATAL15": Decimal("0.15")}

COMMENTS = {
    1: ["Prensagem com defeito, decepcionante.", "Não consegui ouvir até o fim."],
    2: ["Tem uma ou duas boas faixas.", "Esperava bem mais."],
    3: ["Bom, mas irregular.", "Ouvível, sem grandes momentos."],
    4: ["Muito bom, recomendo.", "Ótima produção.", "Cresce a cada audição."],
    5: ["Obra-prima.", "Melhor compra do ano.", "Indispensável na coleção."],
}


def money(value):
    return Decimal(value).quantize(Decimal("0.01"))


def seed(apps, using="default"):
    rng = random.Random(SEED)

    def model(name):
        return apps.get_model("lab", name).objects.db_manager(using)

    labels = _seed_labels(model)
    genres = _seed_genres(model)
    tags = {slug: model("Tag").get_or_create(slug=slug, defaults={"name": name})[0]
            for slug, name in TAGS}
    artists = _seed_artists(model, labels)
    albums = _seed_albums(model, artists, labels, genres, tags)
    tracks = _seed_tracks(model, rng, albums)
    _seed_playlists(model, rng, tracks)
    customers = _seed_customers(model, rng)
    _seed_orders(model, rng, customers, albums)
    _seed_reviews(model, rng, customers, albums)
    _fill_average_ratings(model, albums)


def _seed_labels(model):
    return {
        name: model("Label").get_or_create(
            name=name,
            defaults={"country": country, "founded_year": year, "is_active": active},
        )[0]
        for name, country, year, active in LABELS
    }


def _seed_genres(model):
    genres = {}
    for slug, name, parent in GENRES:
        genres[slug], _ = model("Genre").get_or_create(
            slug=slug, defaults={"name": name, "parent": genres.get(parent)}
        )
    return genres


def _seed_artists(model, labels):
    artists = {}
    for name, country, formed_year, label, active in ARTISTS:
        artists[name], _ = model("Artist").get_or_create(
            name=name,
            defaults={
                "country": country,
                "formed_year": formed_year,
                "label": labels.get(label),
                "is_active": active,
            },
        )
    for name, (members, website, bio, metadata) in PROFILES.items():
        model("ArtistProfile").get_or_create(
            artist=artists[name],
            defaults={
                "members_count": members,
                "website": website,
                "bio": bio,
                "metadata": metadata,
            },
        )
    return artists


def _seed_albums(model, artists, labels, genres, tags):
    artist_labels = {name: label for name, _, _, label, _ in ARTISTS}
    albums = []
    for (artist, title, year, released, fmt, price, stock,
         genre_slugs, tag_slugs, label) in ALBUMS:
        label_name = artist_labels[artist] if label is USE_ARTIST_LABEL else label
        obj, _ = model("Album").get_or_create(
            artist=artists[artist],
            title=title,
            format=fmt,
            defaults={
                "label": labels.get(label_name),
                "year": year,
                "release_date": released,
                "price": Decimal(price),
                "stock": stock,
            },
        )
        obj.genres.add(*[genres[slug] for slug in genre_slugs])
        obj.tags.add(*[tags[slug] for slug in tag_slugs])
        albums.append({
            "obj": obj,
            "artist": artist,
            "title": title,
            "price": Decimal(price),
            "genres": set(genre_slugs),
        })
    return albums


def _tracklist(rng, artist_country, genre_slugs):
    """Sorteia de 5 a 7 faixas com duração compatível com o gênero."""
    first, second = TITLE_WORDS_PT if artist_country == "Brasil" else TITLE_WORDS_EN
    if "punk" in genre_slugs:
        shortest, longest = 80, 190
    elif "progressive-rock" in genre_slugs:
        shortest, longest = 240, 900
    elif genre_slugs & {"jazz", "bebop", "progressive-electronic"}:
        shortest, longest = 200, 620
    else:
        shortest, longest = 150, 390
    explicit_chance = 0.4 if genre_slugs & {"punk", "thrash-metal", "death-metal"} else 0.05

    titles = []
    while len(titles) < rng.randint(5, 7):
        title = f"{rng.choice(first)} {rng.choice(second)}"
        if title not in titles:
            titles.append(title)

    return [
        {
            "title": title,
            "duration_seconds": rng.randint(shortest, longest),
            "is_explicit": rng.random() < explicit_chance,
        }
        for title in titles
    ]


def _seed_tracks(model, rng, albums):
    countries = {name: country for name, country, *_ in ARTISTS}
    tracklists = {}  # edições do mesmo álbum (vinil/CD) repetem as faixas
    tracks = []
    for album in albums:
        if album["title"] in ALBUMS_WITHOUT_TRACKS:
            continue
        key = (album["artist"], album["title"])
        if key not in tracklists:
            tracklists[key] = _tracklist(rng, countries[album["artist"]], album["genres"])
        for number, data in enumerate(tracklists[key], start=1):
            plays = 0 if rng.random() < 0.05 else min(int(rng.paretovariate(1.1) * 700), 250_000)
            obj, _ = model("Track").get_or_create(
                album=album["obj"],
                track_number=number,
                defaults={**data, "plays_count": plays},
            )
            tracks.append({"obj": obj, "artist": album["artist"], "genres": album["genres"]})
    return tracks


def _seed_playlists(model, rng, tracks):
    for index, (name, description, wanted, size) in enumerate(PLAYLISTS):
        created_at = datetime(2025, 1 + index * 2, 10, 18, 0, tzinfo=timezone.utc)
        playlist, _ = model("Playlist").get_or_create(
            name=name, defaults={"description": description, "created_at": created_at}
        )
        pool = [t for t in tracks if wanted is None or t["genres"] & wanted]
        for position, track in enumerate(rng.sample(pool, size), start=1):
            model("PlaylistTrack").get_or_create(
                playlist=playlist,
                track=track["obj"],
                defaults={"position": position, "added_at": created_at + timedelta(days=position)},
            )


def _seed_customers(model, rng):
    customers = []
    for name, city, country, is_vip in CUSTOMERS:
        first, last = name.split()[0], name.split()[-1]
        ascii_name = f"{first}.{last}".lower().translate(str.maketrans("áãâéêíóôõúç", "aaaeeiooouc"))
        registered_at = datetime(2024, 1, 1, 12, 0, tzinfo=timezone.utc) + timedelta(
            days=rng.randint(0, 500)
        )
        obj, _ = model("Customer").get_or_create(
            email=f"{ascii_name}@example.com",
            defaults={
                "name": name,
                "city": city,
                "country": country,
                "is_vip": is_vip,
                "registered_at": registered_at,
            },
        )
        customers.append(obj)
    return customers


def _seed_orders(model, rng, customers, albums):
    buyers = customers[:-CUSTOMERS_WITHOUT_ORDERS]
    sellable = [a for a in albums if a["title"] not in ALBUMS_WITHOUT_SALES]

    for index in range(60):
        # Os primeiros pedidos garantem que todo comprador tenha ao menos um.
        customer = buyers[index] if index < len(buyers) else rng.choice(buyers)
        created_at = ORDERS_START + timedelta(
            days=index * 9 + rng.randint(0, 6), hours=rng.randint(0, 11), minutes=rng.randint(0, 59)
        )
        if index >= 52:
            status = rng.choice(["pending", "paid", "shipped"])
        else:
            status = rng.choices(
                ["paid", "shipped", "canceled", "pending"], weights=[30, 45, 15, 10]
            )[0]

        items = []
        for album in rng.sample(sellable, rng.choices([1, 2, 3, 4], weights=[35, 35, 20, 10])[0]):
            quantity = rng.choices([1, 2, 3], weights=[78, 16, 6])[0]
            # Preço da época da compra, nem sempre igual ao preço atual.
            unit_price = money(album["price"] * rng.choice(
                [Decimal("1.00"), Decimal("1.00"), Decimal("0.95"), Decimal("0.90")]
            ))
            items.append((album["obj"], quantity, unit_price))

        coupon, discount = None, Decimal("0")
        if rng.random() < 0.25:
            coupon = rng.choice(list(COUPONS))
            subtotal = sum(quantity * price for _, quantity, price in items)
            discount = money(subtotal * COUPONS[coupon])

        order, _ = model("Order").get_or_create(
            customer=customer,
            created_at=created_at,
            defaults={"status": status, "coupon": coupon, "discount": discount},
        )
        for album_obj, quantity, unit_price in items:
            model("OrderItem").get_or_create(
                order=order,
                album=album_obj,
                defaults={"quantity": quantity, "unit_price": unit_price},
            )


def _seed_reviews(model, rng, customers, albums):
    reviewers = customers[:-CUSTOMERS_WITHOUT_REVIEWS]
    reviewable = [a["obj"] for a in albums if a["title"] not in ALBUMS_WITHOUT_REVIEWS]

    # Uma review garantida por álbum; o restante é sorteado sem repetir o par.
    pairs = [(album, rng.randrange(len(reviewers))) for album in reviewable]
    taken = {(album.pk, who) for album, who in pairs}
    free = [(album, who) for album in reviewable for who in range(len(reviewers))
            if (album.pk, who) not in taken]
    pairs += rng.sample(free, 80 - len(pairs))

    for album, who in pairs:
        rating = rng.choices([1, 2, 3, 4, 5], weights=[6, 10, 18, 32, 34])[0]
        roll = rng.random()
        if roll < 0.15:
            comment = None
        elif roll < 0.25:
            comment = ""
        else:
            comment = rng.choice(COMMENTS[rating])
        created_at = ORDERS_START + timedelta(days=rng.randint(0, 540), hours=rng.randint(0, 11))
        model("Review").get_or_create(
            album=album,
            customer=reviewers[who],
            defaults={"rating": rating, "comment": comment, "created_at": created_at},
        )


def _fill_average_ratings(model, albums):
    """Preenche o cache só onde está vazio, para não sobrescrever valores existentes."""
    from django.db.models import Avg

    pending = model("Album").filter(
        pk__in=[a["obj"].pk for a in albums], average_rating__isnull=True
    ).annotate(avg=Avg("reviews__rating"))
    for album in pending:
        if album.avg is not None:
            model("Album").filter(pk=album.pk).update(average_rating=money(str(album.avg)))
