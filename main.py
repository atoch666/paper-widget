import os
import random
import requests
from datetime import datetime


# ============================================================
# NOTION
# ============================================================

NOTION_API_KEY = os.environ.get("NOTION_API_KEY")
DATABASE_ID = os.environ.get("NOTION_DATABASE_ID")

NOTION_HEADERS = {
    "Authorization": f"Bearer {NOTION_API_KEY}",
    "Content-Type": "application/json",
    "Notion-Version": "2022-06-28"
}


# ============================================================
# DEINE INTERESSEN
#
# Python:
# Montag = 0
# Dienstag = 1
# Mittwoch = 2
# ...
# Sonntag = 6
# ============================================================

TOPICS_BY_WEEKDAY = {

    0: "animal cognition",       # Montag

    1: "plant biology",          # Dienstag

    2: "ecology",                # Mittwoch

    3: "evolutionary biology",   # Donnerstag

    4: "neuroscience",           # Freitag

    5: "animal behaviour",       # Samstag

    6: "conservation biology"    # Sonntag
}


# ============================================================
# THEMA FÜR HEUTE
# ============================================================

def get_today_topic():

    weekday = datetime.now().weekday()

    topic = TOPICS_BY_WEEKDAY[weekday]

    print("Heute gewähltes Thema:", topic)

    return topic


# ============================================================
# OPENALEX PAPERS ABRUFEN
# ============================================================

def fetch_papers(topic):

    url = "https://api.openalex.org/works"

    params = {
        "search": topic,
        "per-page": 50,
        "sort": "publication_date:desc"
    }

    response = requests.get(
        url,
        params=params,
        timeout=30
    )

    response.raise_for_status()

    data = response.json()

    return data.get("results", [])


# ============================================================
# AUTOREN LESEN
# ============================================================

def get_authors(paper):

    authors = []

    for authorship in paper.get("authorships", []):

        author = authorship.get("author", {})

        name = author.get("display_name")

        if name:
            authors.append(name)

    return ", ".join(authors)


# ============================================================
# JOURNAL LESEN
# ============================================================

def get_journal(paper):

    location = paper.get("primary_location")

    if not location:
        return ""

    source = location.get("source")

    if not source:
        return ""

    return source.get("display_name", "")


# ============================================================
# LINK HOLEN
#
# Priorität:
# 1. DOI
# 2. Publisher Landing Page
# 3. OpenAlex Link
# ============================================================

def get_link(paper):

    doi = paper.get("doi")

    if doi:
        return doi

    location = paper.get("primary_location")

    if location:

        landing_page = location.get(
            "landing_page_url"
        )

        if landing_page:
            return landing_page

    return paper.get("id")


# ============================================================
# PRÜFEN, OB PAPER BEREITS IN NOTION EXISTIERT
# ============================================================

def paper_exists_in_notion(title, link):

    url = (
        f"https://api.notion.com/v1/databases/"
        f"{DATABASE_ID}/query"
    )

    filters = []

    # Prüfe Link
    if link:

        filters.append(
            {
                "property": "Link",
                "url": {
                    "equals": link
                }
            }
        )

    # Prüfe Titel
    if title:

        filters.append(
            {
                "property": "Name",
                "title": {
                    "equals": title
                }
            }
        )

    query = {
        "filter": {
            "or": filters
        },
        "page_size": 1
    }

    response = requests.post(
        url,
        headers=NOTION_HEADERS,
        json=query,
        timeout=30
    )

    if response.status_code != 200:

        raise Exception(
            "Fehler bei Notion-Duplikatprüfung: "
            + response.text
        )

    data = response.json()

    results = data.get("results", [])

    return len(results) > 0


# ============================================================
# NEUES PAPER AUSWÄHLEN
# ============================================================

def choose_new_paper(topic):

    papers = fetch_papers(topic)

    if not papers:

        print("Keine Papers gefunden.")
        return None

    # Reihenfolge etwas durchmischen
    random.shuffle(papers)

    for paper in papers:

        title = paper.get("title")

        if not title:
            continue

        link = get_link(paper)

        print()
        print("Prüfe:")
        print(title)

        exists = paper_exists_in_notion(
            title,
            link
        )

        if exists:

            print("Schon vorhanden → überspringen")

            continue

        print("Neues Paper gefunden!")

        return {

            "title": title,

            "link": link,

            "authors": get_authors(paper),

            "journal": get_journal(paper),

            "date": paper.get(
                "publication_date",
                ""
            ),

            "topic": topic
        }

    print(
        "Alle gefundenen Papers "
        "sind bereits in Notion."
    )

    return None


# ============================================================
# PAPER IN NOTION SPEICHERN
# ============================================================

def add_to_notion(paper):

    if not paper:

        print("Kein neues Paper verfügbar.")

        return

    if not NOTION_API_KEY:

        raise Exception(
            "NOTION_API_KEY fehlt."
        )

    if not DATABASE_ID:

        raise Exception(
            "NOTION_DATABASE_ID fehlt."
        )

    data = {

        "parent": {
            "database_id": DATABASE_ID
        },

        "properties": {

            "Name": {

                "title": [
                    {
                        "text": {
                            "content":
                            paper["title"]
                        }
                    }
                ]
            },

            "Link": {

                "url":
                paper["link"]
            },

            "Topic": {

                "rich_text": [
                    {
                        "text": {
                            "content":
                            paper["topic"]
                        }
                    }
                ]
            },

            "Authors": {

                "rich_text": [
                    {
                        "text": {
                            "content":
                            paper["authors"]
                        }
                    }
                ]
            },

            "Journal": {

                "rich_text": [
                    {
                        "text": {
                            "content":
                            paper["journal"]
                        }
                    }
                ]
            }
        }
    }

    response = requests.post(
        "https://api.notion.com/v1/pages",
        headers=NOTION_HEADERS,
        json=data,
        timeout=30
    )

    if response.status_code == 200:

        print()
        print(
            "✅ Paper erfolgreich "
            "zu Notion hinzugefügt!"
        )

        print(
            "Titel:",
            paper["title"]
        )

        print(
            "Thema:",
            paper["topic"]
        )

        print(
            "Journal:",
            paper["journal"]
        )

        print(
            "Link:",
            paper["link"]
        )

    else:

        print(
            "❌ Fehler bei Notion:",
            response.text
        )

        raise Exception(
            "Notion upload failed"
        )


# ============================================================
# START
# ============================================================

if __name__ == "__main__":

    print(
        "===== Daily Paper Bot ====="
    )

    topic = get_today_topic()

    paper = choose_new_paper(topic)

    add_to_notion(paper)
