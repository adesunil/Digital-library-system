import os
from datetime import datetime, timedelta, timezone
from xml.sax.saxutils import escape

from extensions import db
from models import (
    Book,
    BorrowRequest,
    Category,
    Donation,
    ExchangeRequest,
    Notification,
    ReturnRecord,
    User,
)


def _utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _generate_svg_cover(filename: str, title: str, author: str, accent_hex: str, bg_hex: str) -> str:
    """Generate a crisp, attractive SVG book cover in static/images/covers/."""
    covers_dir = os.path.join(os.path.dirname(__file__), "static", "images", "covers")
    os.makedirs(covers_dir, exist_ok=True)
    filepath = os.path.join(covers_dir, filename)

    # Wrap title into up to 3 lines
    words = title.split()
    lines = []
    current = ""
    for w in words:
        if len(current) + len(w) + 1 <= 18:
            current = f"{current} {w}".strip()
        else:
            lines.append(current)
            current = w
    if current:
        lines.append(current)
    lines = lines[:3]

    title_svg = ""
    start_y = 145
    for idx, line in enumerate(lines):
        title_svg += (
            f'<text x="150" y="{start_y + idx * 28}" text-anchor="middle" '
            f'font-family="Georgia, serif" font-size="21" font-weight="bold" fill="#FAF7F2">'
            f"{escape(line)}</text>"
        )

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 420" width="300" height="420">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{bg_hex}"/>
      <stop offset="100%" stop-color="#0D2818"/>
    </linearGradient>
    <linearGradient id="gold" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#C9A227"/>
      <stop offset="50%" stop-color="#F3D977"/>
      <stop offset="100%" stop-color="#C9A227"/>
    </linearGradient>
  </defs>
  <rect width="300" height="420" rx="12" fill="url(#bg)"/>
  <rect x="14" y="14" width="272" height="392" rx="8" fill="none" stroke="url(#gold)" stroke-width="1.5" opacity="0.75"/>
  <rect x="22" y="22" width="256" height="376" rx="5" fill="none" stroke="url(#gold)" stroke-width="0.6" opacity="0.45"/>
  <rect x="0" y="0" width="16" height="420" fill="#07190F" opacity="0.45"/>
  <circle cx="150" cy="82" r="24" fill="{accent_hex}" opacity="0.25" stroke="url(#gold)" stroke-width="1.5"/>
  <path d="M138 74 L150 79 L162 74 L162 90 L150 95 L138 90 Z" fill="none" stroke="#F3D977" stroke-width="1.8" stroke-linejoin="round"/>
  <line x1="150" y1="79" x2="150" y2="95" stroke="#F3D977" stroke-width="1.4"/>
  {title_svg}
  <line x1="95" y1="242" x2="205" y2="242" stroke="url(#gold)" stroke-width="1.5" opacity="0.8"/>
  <text x="150" y="274" text-anchor="middle" font-family="sans-serif" font-size="13" fill="#E5DFD3" letter-spacing="1">{escape(author[:26])}</text>
  <text x="150" y="366" text-anchor="middle" font-family="sans-serif" font-size="9" fill="#C9A227" letter-spacing="2">DIGITAL PUBLIC LIBRARY</text>
</svg>"""

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(svg)

    return f"images/covers/{filename}"


def seed_database():
    """Populate initial categories, users, books, and sample workflows if database is empty."""
    # Ensure default cover exists
    _generate_svg_cover("default_cover.svg", "Community Library Edition", "Public Collection", "#22C55E", "#14532D")

    if User.query.first() is not None:
        return

    # 1. Users
    admin = User(
        full_name="Mr. Sunil ade",
        username="sunil",
        email="sunilade@library.org",
        role="admin",
        phone="+91 9019535764",
        institution="Central Community Library Trust",
        bio="Library Director overseeing digital public access and school outreach.",
        preferred_language="en",
    )
    admin.set_password("Sunil@123")

    librarian = User(
        full_name="Mr. Srishanth",
        username="srishanth",
        email="srishanth@library.org",
        role="librarian",
        phone="+91 7205754641",
        institution="Greenwood Public Library",
        bio="Head Librarian managing catalog curation, donations, and lending.",
        preferred_language="en",
    )
    librarian.set_password("Srishanth@123")

    member1 = User(
        full_name="Mrs.Sonika",
        username="sonika",
        email="sonika@library.org",
        role="member",
        phone="+91 8865665705",
        institution="Government Engineering College",
        bio="Avid reader of science, world literature, and environmental studies.",
        preferred_language="en",
    )
    member1.set_password("Sonika@123")

    member2 = User(
        full_name="Mrs.Sneha",
        username="sneha",
        email="sneha@library.org",
        role="member",
        phone="+91 8754369547",
        institution="Government Engineering College",
        bio="Passionate about mathematics, history, and community book exchanges.",
        preferred_language="en",
    )
    member2.set_password("Sneha@123")

    db.session.add_all([admin, librarian, member1, member2])
    db.session.flush()

    # 2. Categories
    cat_specs = [
        ("Science & Technology", "science-technology", "Physics, biology, computing, and engineering.", "fa-atom", "#166534"),
        ("Literature & Fiction", "literature-fiction", "Classic novels, poetry, and contemporary stories.", "fa-feather-pointed", "#15803d"),
        ("History & Culture", "history-culture", "World history, heritage, and social studies.", "fa-landmark", "#b45309"),
        ("Mathematics & Logic", "mathematics-logic", "Pure and applied mathematics, puzzles, and logic.", "fa-square-root-variable", "#0f766e"),
        ("Children & Young Adult", "children-ya", "Illustrated stories, fables, and youth learning.", "fa-child-reaching", "#ca8a04"),
        ("Philosophy & Ethics", "philosophy-ethics", "Critical thinking, values, and human wisdom.", "fa-compass", "#1e3a8a"),
        ("Reference & Textbooks", "reference-textbooks", "Academic guides, encyclopedias, and exam prep.", "fa-graduation-cap", "#7c2d12"),
        ("Arts & Design", "arts-design", "Visual arts, architecture, music, and craft.", "fa-palette", "#831843"),
    ]
    categories = {}
    for name, slug, desc, icon, color in cat_specs:
        c = Category(name=name, slug=slug, description=desc, icon=icon, color=color)
        db.session.add(c)
        categories[slug] = c
    db.session.flush()

    # 3. Sample Books with generated SVG covers
    book_specs = [
        {
            "title": "A Brief History of Time",
            "author": "Stephen Hawking",
            "isbn": "978-0553380163",
            "cat": "science-technology",
            "pub": "Bantam Books",
            "year": 1998,
            "lang": "English",
            "desc": "A landmark exploration of cosmology, black holes, the Big Bang, and the nature of space and time for general readers.",
            "featured": True,
            "exchange": False,
            "donor": member1,
            "owner": None,
            "bg": "#14532D",
            "accent": "#22C55E",
            "copies": 2,
        },
        {
            "title": "Malgudi Days",
            "author": "R. K. Narayan",
            "isbn": "978-0143039655",
            "cat": "literature-fiction",
            "pub": "Penguin Classics",
            "year": 2006,
            "lang": "English",
            "desc": "Beloved collection of short stories set in the fictional South Indian town of Malgudi, capturing everyday warmth and humor.",
            "featured": True,
            "exchange": False,
            "donor": member2,
            "owner": None,
            "bg": "#1B4332",
            "accent": "#D4AF37",
            "copies": 2,
        },
        {
            "title": "Wings of Fire",
            "author": "A. P. J. Abdul Kalam",
            "isbn": "978-8173711466",
            "cat": "history-culture",
            "pub": "Universities Press",
            "year": 1999,
            "lang": "English",
            "desc": "Inspiring autobiography of India's Missile Man and former President, chronicling perseverance, science, and service.",
            "featured": True,
            "exchange": False,
            "donor": librarian,
            "owner": None,
            "bg": "#1E3A2F",
            "accent": "#EAB308",
            "copies": 3,
        },
        {
            "title": "The Man Who Knew Infinity",
            "author": "Robert Kanigel",
            "isbn": "978-0671750619",
            "cat": "mathematics-logic",
            "pub": "Washington Square Press",
            "year": 1992,
            "lang": "English",
            "desc": "The extraordinary biography of mathematical genius Srinivasa Ramanujan and his collaboration with G. H. Hardy.",
            "featured": True,
            "exchange": False,
            "donor": member1,
            "owner": None,
            "bg": "#134E4A",
            "accent": "#F59E0B",
            "copies": 1,
        },
        {
            "title": "Mookajjiya Kanasugalu",
            "author": "K. Shivaram Karanth",
            "isbn": "978-8172865122",
            "cat": "literature-fiction",
            "pub": "Sapna Book House",
            "year": 2010,
            "lang": "Kannada",
            "desc": "Jnanpith Award-winning Kannada classic exploring human civilization, faith, and wisdom through the eyes of Mookajji.",
            "featured": False,
            "exchange": False,
            "donor": librarian,
            "owner": None,
            "bg": "#3F2E18",
            "accent": "#FBBF24",
            "copies": 2,
        },
        {
            "title": "Godan",
            "author": "Munshi Premchand",
            "isbn": "978-8126705436",
            "cat": "literature-fiction",
            "pub": "Rajkamal Prakashan",
            "year": 2008,
            "lang": "Hindi",
            "desc": "One of the greatest Hindi novels depicting rural life, dignity, and social struggle in early twentieth-century India.",
            "featured": False,
            "exchange": False,
            "donor": member2,
            "owner": None,
            "bg": "#4A1D1F",
            "accent": "#F59E0B",
            "copies": 2,
        },
        {
            "title": "Clean Code",
            "author": "Robert C. Martin",
            "isbn": "978-0132350884",
            "cat": "reference-textbooks",
            "pub": "Prentice Hall",
            "year": 2008,
            "lang": "English",
            "desc": "A practical handbook of agile software craftsmanship, readable architecture, and maintainable engineering practices.",
            "featured": False,
            "exchange": False,
            "donor": admin,
            "owner": None,
            "bg": "#0F3D2E",
            "accent": "#34D399",
            "copies": 2,
        },
        {
            "title": "The Little Prince",
            "author": "Antoine de Saint-Exupery",
            "isbn": "978-0156012195",
            "cat": "children-ya",
            "pub": "Harcourt",
            "year": 2000,
            "lang": "English",
            "desc": "Poetic fable about friendship, imagination, and seeing with the heart, cherished by young readers and adults alike.",
            "featured": False,
            "exchange": False,
            "donor": member1,
            "owner": None,
            "bg": "#1E3A5F",
            "accent": "#FCD34D",
            "copies": 2,
        },
        {
            "title": "Meditations",
            "author": "Marcus Aurelius",
            "isbn": "978-0140449334",
            "cat": "philosophy-ethics",
            "pub": "Penguin Classics",
            "year": 2006,
            "lang": "English",
            "desc": "Timeless personal reflections on Stoic philosophy, resilience, duty, and inner calm.",
            "featured": False,
            "exchange": True,
            "donor": member1,
            "owner": member1,
            "bg": "#27272A",
            "accent": "#D4AF37",
            "copies": 1,
        },
        {
            "title": "Ways of Seeing",
            "author": "John Berger",
            "isbn": "978-0140135152",
            "cat": "arts-design",
            "pub": "Penguin Books",
            "year": 1990,
            "lang": "English",
            "desc": "Influential essay collection examining how we interpret visual art, photography, and everyday imagery.",
            "featured": False,
            "exchange": True,
            "donor": member2,
            "owner": member2,
            "bg": "#3B1D36",
            "accent": "#F472B6",
            "copies": 1,
        },
        {
            "title": "Cosmos",
            "author": "Carl Sagan",
            "isbn": "978-0345539434",
            "cat": "science-technology",
            "pub": "Ballantine Books",
            "year": 2013,
            "lang": "English",
            "desc": "A poetic journey across 15 billion years of cosmic evolution, science, and human curiosity.",
            "featured": False,
            "exchange": True,
            "donor": member1,
            "owner": member1,
            "bg": "#0C2D48",
            "accent": "#38BDF8",
            "copies": 1,
        },
        {
            "title": "Kusumabale",
            "author": "Devanoora Mahadeva",
            "isbn": "978-8172863203",
            "cat": "history-culture",
            "pub": "Abhinava Prakashana",
            "year": 2012,
            "lang": "Kannada",
            "desc": "Celebrated Kannada literary work blending oral folk traditions with profound social commentary.",
            "featured": False,
            "exchange": False,
            "donor": librarian,
            "owner": None,
            "bg": "#14532D",
            "accent": "#FBBF24",
            "copies": 1,
        },
    ]

    created_books = []
    for idx, spec in enumerate(book_specs, start=1):
        cover_path = _generate_svg_cover(
            f"cover_{idx}.svg",
            spec["title"],
            spec["author"],
            spec["accent"],
            spec["bg"],
        )
        book = Book(
            title=spec["title"],
            author=spec["author"],
            isbn=spec["isbn"],
            category_id=categories[spec["cat"]].id,
            cover_image=cover_path,
            publisher=spec["pub"],
            publication_year=spec["year"],
            language=spec["lang"],
            description=spec["desc"],
            condition="Like New" if idx % 2 == 0 else "Good",
            availability_status="available",
            total_copies=spec["copies"],
            available_copies=spec["copies"],
            donor_id=spec["donor"].id,
            donor_name=spec["donor"].full_name,
            owner_id=spec["owner"].id if spec["owner"] else None,
            is_featured=spec["featured"],
            is_for_exchange=spec["exchange"],
            created_at=_utcnow() - timedelta(days=15 - idx),
        )
        db.session.add(book)
        created_books.append(book)
    db.session.flush()

    # 4. Sample Donations (approved + 1 pending)
    don1 = Donation(
        book_id=created_books[0].id,
        donor_id=member1.id,
        donor_name=member1.full_name,
        donor_email=member1.email,
        donor_phone=member1.phone,
        organization_name=member1.institution,
        notes="Donating my personal copy for students interested in astrophysics.",
        status="approved",
        reviewed_by=librarian.id,
        review_notes="Verified condition. Added to Science & Technology.",
        created_at=_utcnow() - timedelta(days=12),
        reviewed_at=_utcnow() - timedelta(days=11),
    )
    don2 = Donation(
        book_id=created_books[1].id,
        donor_id=member2.id,
        donor_name=member2.full_name,
        donor_email=member2.email,
        donor_phone=member2.phone,
        organization_name=member2.institution,
        notes="Classic Indian literature for community reading circle.",
        status="approved",
        reviewed_by=librarian.id,
        review_notes="Approved and cataloged.",
        created_at=_utcnow() - timedelta(days=10),
        reviewed_at=_utcnow() - timedelta(days=9),
    )
    db.session.add_all([don1, don2])

    # 5. Sample Borrow Requests & Return Record
    br1 = BorrowRequest(
        book_id=created_books[2].id,  # Wings of Fire (3 copies)
        borrower_id=member1.id,
        status="approved",
        request_date=_utcnow() - timedelta(days=6),
        approved_at=_utcnow() - timedelta(days=5),
        borrow_date=_utcnow() - timedelta(days=5),
        due_date=_utcnow() + timedelta(days=9),
        approved_by=librarian.id,
        notes="For school biography presentation.",
    )
    created_books[2].available_copies -= 1

    br2 = BorrowRequest(
        book_id=created_books[6].id,  # Clean Code
        borrower_id=member2.id,
        status="returned",
        request_date=_utcnow() - timedelta(days=14),
        approved_at=_utcnow() - timedelta(days=13),
        borrow_date=_utcnow() - timedelta(days=13),
        due_date=_utcnow() - timedelta(days=1),
        approved_by=librarian.id,
        notes="Software engineering coursework.",
    )
    db.session.add_all([br1, br2])
    db.session.flush()

    ret1 = ReturnRecord(
        borrow_request_id=br2.id,
        book_id=created_books[6].id,
        borrower_id=member2.id,
        return_request_date=_utcnow() - timedelta(days=2),
        return_date=_utcnow() - timedelta(days=2),
        status="approved",
        is_overdue=False,
        overdue_days=0,
        condition_on_return="Like New",
        approved_by=librarian.id,
        notes="Returned on time in great condition.",
    )
    db.session.add(ret1)

    # 6. Sample Exchange Request
    ex1 = ExchangeRequest(
        requester_id=member2.id,
        owner_id=member1.id,
        requested_book_id=created_books[8].id,  # Meditations (owned by member1)
        offered_book_id=created_books[9].id,    # Ways of Seeing (owned by member2)
        offered_book_title=created_books[9].title,
        offered_book_author=created_books[9].author,
        offered_book_condition="Like New",
        message="Hi Ananya! Would love to swap Ways of Seeing for your copy of Meditations for a month.",
        status="pending",
    )
    db.session.add(ex1)

    # 7. Sample Notifications
    n1 = Notification(
        user_id=member1.id,
        title="New Book Exchange Request",
        message="Rohan Kulkarni offered 'Ways of Seeing' in exchange for 'Meditations'.",
        link="/exchange/requests",
        notification_type="exchange",
    )
    n2 = Notification(
        user_id=member1.id,
        title="Borrow Request Approved",
        message="Your request to borrow 'Wings of Fire' was approved by the librarian.",
        link="/borrowing/history",
        notification_type="borrow",
    )
    db.session.add_all([n1, n2])

    db.session.commit()
