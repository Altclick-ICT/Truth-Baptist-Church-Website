"""Create the database, the first admin user, and starter content.

Run once after installing:      python seed.py
Safe to re-run: it will not duplicate existing records.
"""
import os
from datetime import date, datetime

from app import create_app
from models import db, User, Ministry, MinistryItem, StaffMember, Sermon, Event

# Ministry categories. Each: (name, short_label, headline, card_blurb, intro,
#                             scripture, icon, accent, contact_note, [sub-items])
# Sub-item: (name, meeting_time, age_range, description)
MINISTRIES = [
    dict(
        name="Children's Ministry", short_label='Children', icon='👧', accent='m1',
         image='ministries/childrens-ministry.jpg',
        headline='Reaching the next generation with the Gospel.',
        description='Bible clubs, Sunday School and Awana teaching children the Word '
                    'in a safe, caring environment.',
        scripture='"Suffer little children, and forbid them not, to come unto me." — Matthew 19:14',
        intro='Our children\'s ministry exists to plant the Word of God in young hearts '
              'early. Through Sunday School, our midweek Awana programme and a network '
              'of weekly Bible clubs across Abuja, children hear the Gospel in a way '
              'they can understand, learn to memorise Scripture, and are cared for by '
              'workers who love them. Parents can be confident their children are in a '
              'safe and orderly environment at every service.',
        contact_note='Parents are always welcome to sit in and see how our classes run. '
                     'Speak to any of our workers after a service.',
        items=[
            ('Sunday School', 'Sundays, 9:00 AM', 'All ages',
             'Age-graded Bible classes for children every Sunday morning before the '
             'main worship service, with lessons, singing and memory verses.'),
            ('Awana', 'Thursdays, 5:00 PM', 'Children',
             'Our midweek children\'s programme, combining Bible lessons, Scripture '
             'memory, games and awards to help children build a lasting knowledge of '
             'God\'s Word.'),
            ('Weekly Bible Clubs', 'Various days across Abuja', 'Children & families',
             'We run 24 Bible clubs each week in neighbourhoods around the city, '
             'bringing Bible lessons directly to children where they live. These clubs '
             'have opened doors to many families in our community.'),
        ]),

    dict(
        name='Youth Ministry', short_label='Youth', icon='🔥', accent='m2',
         image='ministries/bible-clubs.jpg',
        headline='Building young lives on the Truth.',
        description='Helping teenagers and young adults stand firm on God\'s Word in '
                    'a changing world.',
        scripture='"Let no man despise thy youth; but be thou an example of the believers." — 1 Timothy 4:12',
        intro='Our youth ministry helps teenagers move from simply attending church to '
              'owning their faith. Each week young people gather for Bible teaching that '
              'speaks honestly to the pressures they face, alongside fellowship and '
              'friendship with others walking the same road. Our aim is to see a '
              'generation of young Nigerians grounded in Scripture and useful in the '
              'Lord\'s service.',
        items=[
            ('Youth Meeting', 'Fridays, 5:00 PM', 'Teenagers & young adults',
             'Our weekly gathering for Bible teaching, singing, and open discussion '
             'about living for Christ at school, at home and among friends.'),
            ('Youth in the Services', 'Sundays & Thursdays', 'Teenagers',
             'Young people are not spectators here. They take part in singing, ushering, '
             'media and soulwinning alongside the rest of the church family.'),
            ('S.M.I.T.E. Camp', 'Annually', 'Teenagers',
             'Our young people attend the Student Missions Institute for Training in '
             'Evangelism, where they are equipped to run Bible clubs and win children '
             'to Christ. See the S.M.I.T.E. section below.'),
        ]),

    dict(
        name='Prison Ministry', short_label='Prison', icon='⛓', accent='m3',
        image='ministries/prison-ministry.jpg',
        headline='Taking hope behind prison walls.',
        description='Serving over 40 correctional facilities across 16 states with the '
                    'Gospel of Jesus Christ.',
        scripture='"I was in prison, and ye came unto me." — Matthew 25:36',
        intro='What began as a small local outreach has grown into one of our most '
              'far-reaching ministries. In partnership with Prison Alliance '
              'International, our teams now serve more than 40 correctional facilities '
              'across 16 states, bringing the Gospel, Bible study materials and '
              'practical encouragement to men and women society has forgotten. Workers '
              'from around the country are trained through this ministry.',
        contact_note='This ministry always needs more trained workers and prayer '
                     'partners. Get in touch if the Lord is stirring your heart.',
        items=[
            ('Facility Visits', 'Scheduled throughout the year', 'Trained workers',
             'Teams travel to correctional facilities to preach, distribute Bibles and '
             'follow up with inmates who have professed faith in Christ.'),
            ('Worker Training', 'Held alongside our annual conference', 'Volunteers',
             'Training sessions equip prison ministry workers from churches across '
             'Nigeria with the tools and doctrine needed for effective ministry.'),
        ]),

    dict(
        name='Providence Baptist Seminary', short_label='Seminary', icon='📖', accent='m5',
         image='ministries/providence-seminary-logo.jpg', image_is_logo=True,
        headline='Where calling meets training.',
        description='Training preachers and church leaders for Nigeria and beyond.',
        scripture='"Study to shew thyself approved unto God." — 2 Timothy 2:15',
        intro='Providence Baptist Seminary is a ministry of Truth Baptist Church, '
              'founded to train men and women called to serve the Lord. Students '
              'receive solid grounding in Bible doctrine, preaching, and pastoral '
              'work, and are sent out to strengthen and plant churches across Nigeria. '
              'Many of our graduates now serve in pulpits and mission fields nationwide.',
        link_label='Enquire about enrolment',
        contact_note='If God has called you to full-time service, we would be glad to '
                     'speak with you about training here.',
        items=[
            ('Bible & Doctrine', 'Term-time classes', 'Called men & women',
             'Systematic study of Scripture and Baptist doctrine, forming the '
             'foundation of every course of study.'),
            ('Practical Ministry', 'Alongside classroom study', 'All students',
             'Students serve in the local church while they train — soulwinning, '
             'teaching, and assisting in the ministries of Truth Baptist Church.'),
        ]),

    dict(
        name='Soul-Winning & Leadership Conference', short_label='S.W.L.C.',
        icon='📣', accent='m5',
        image='ministries/swlc.jpg',
        headline='Strengthening churches across Nigeria.',
        description='Our annual national conference for pastors and church workers, '
                    'plus regional meetings nationwide.',
        scripture='"He that winneth souls is wise." — Proverbs 11:30',
        intro='The Soul-Winning & Leadership Conference (S.W.L.C.) is the flagship '
              'conference ministry of Truth Baptist Church. Each year we host the '
              'National S.W.L.C. here in Nyanya-Abuja, and our team travels to hold '
              'regional conferences in cities across the country. Pastors, workers and '
              'church members gather for preaching, practical training in evangelism, '
              'and fellowship with like-minded churches. Every church represented '
              'receives a box of Scriptures, and every morning attendee receives a '
              'conference manual.',
        contact_note='Pastors: contact us to register your church, or to enquire about '
                     'hosting a regional conference in your city.',
        items=[
            ('National S.W.L.C.', 'Annually', 'Pastors, workers & members',
             'Hosted at Truth Baptist Church, Nyanya-Abuja. Our largest gathering of '
             'the year, drawing delegates from churches right across Nigeria for '
             'several days of preaching and training.'),
            ('Regional Conferences', 'Throughout the year', 'Open to nearby churches',
             'We take the conference to the regions — meetings have been held in Jos, '
             'Calabar, Port Harcourt, Ibadan and Ogbomoso, hosted by partnering '
             'Independent Baptist churches.'),
            ('Ministry Presentations', 'During each conference', 'All delegates',
             'Delegates are introduced to the wider work: Providence Baptist College & '
             'Seminary, S.M.I.T.E., the prison ministry, correspondence training and '
             'Christian media outreach.'),
            ('Scriptures & Materials', 'At every conference', 'Every church represented',
             'Boxes of Scriptures are distributed to each church represented, alongside '
             'training manuals and materials from partnering mission agencies.'),
        ]),

    dict(
        name='S.M.I.T.E. Youth Camp', short_label='S.M.I.T.E.', icon='⚡', accent='m2',
        image='ministries/smite-logo.jpg', image_is_logo=True,
        headline='Equipping teenagers to reach children for Christ.',
        description='A five-day training camp where young people learn to run Bible '
                    'clubs and win souls — then practise it the same week.',
        scripture='"Let no man despise thy youth; but be thou an example." — 1 Timothy 4:12',
        intro='S.M.I.T.E. stands for the Student Missions Institute for Training in '
              'Evangelism. It is a five-day camp where teenagers from Bible-believing '
              'churches across Nigeria do more than listen to preaching — they are '
              'trained to reach others. Mornings are given to instruction in running '
              'Bible clubs, leading a child to Christ, teaching a Bible story, Scripture '
              'memory, leading singing and using evangelism tools. Afternoons put that '
              'training straight to work as teams go out and conduct Bible clubs in the '
              'surrounding area. Evenings close with preaching, special singing and '
              'drama presentations from the churches represented. The National camp is '
              'hosted here in Nyanya-Abuja, with regional camps elsewhere in Nigeria and '
              'sister camps in Kenya, Uganda, Ghana and Tanzania.',
        contact_note='Pastors: if you would like to build a youth ministry in your '
                     'church, let us equip your young people at S.M.I.T.E. Contact us '
                     'with the number attending as early as possible.',
        items=[
            ('Morning Training', 'Daily, from 9:00 AM', 'Teenagers',
             'Instruction in conducting Bible clubs, winning children to Christ, '
             'teaching Bible stories, Scripture memory, leading songs and using '
             'evangelism tools.'),
            ('Afternoon Bible Clubs', 'Daily', 'All campers',
             'Campers go out in teams to run Bible clubs in the local area, putting '
             'the morning\'s training into practice the very same day.'),
            ('Evening Services', 'Daily', 'Everyone',
             'Preaching from Nigerian pastors and visiting preachers, with song '
             'specials and dramas presented by the churches attending.'),
            ('Memory Verses', 'Before camp', 'Every camper',
             'Campers arrive having memorised a set list of passages: Romans 3:23, '
             'Romans 6:23, 2 Peter 3:18, Hebrews 9:22, Revelation 3:20, John 14:2-3 '
             'and 1 John 1:9.'),
            ('Registration', 'Confirm in advance', 'Participating churches',
             'Churches should confirm attendance numbers ahead of time by call, text '
             'or email. Camp begins Monday at 9:00 AM, so campers are encouraged to '
             'arrive for the Sunday evening service.'),
        ]),

    dict(
        name='Outreach & Missions', short_label='Outreach', icon='🌍', accent='m6',
         image='ministries/outreach.jpg',
        headline='Reaching Abuja and the nations.',
        description='Soulwinning, visitation, conferences and missions support at home '
                    'and abroad.',
        scripture='"Go ye into all the world, and preach the gospel." — Mark 16:15',
        intro='From the streets of Nyanya to churches across West Africa, outreach is '
              'at the heart of who we are. Every week our members go out in soulwinning '
              'and visitation, and our weekly Bible clubs carry the Gospel into homes '
              'across the city. We also support missionaries and church planting work '
              'at home and abroad, believing every local church shares in the Great '
              'Commission.',
        contact_note='Join us on a Saturday for soulwinning and visitation — no '
                     'experience needed, you will go out with an experienced member.',
        items=[
            ('Soulwinning & Visitation', 'Saturdays', 'All members',
             'Teams go door to door and follow up visitors, sharing the Gospel and '
             'inviting families to church.'),
            ('Missions Support', 'Ongoing', 'Church-wide',
             'We support missionaries and church planting work at home and abroad, '
             'believing every local church shares in the Great Commission.'),
        ]),
]

FB = 'https://www.facebook.com/Abuja.Impact.Ministries/videos/'

# Sermons and short videos published on the church Facebook page.
# Titles were recovered from each post's own description. Facebook does not
# expose post dates to signed-out visitors, so preached_on is left blank —
# fill the dates in from the admin panel when convenient.
#
# Listed in the order they should appear: the sermon series first, in sequence,
# then the shorter devotional and conference videos.
FB_VIDEOS = [
    # ---- Sermon series: Insecurity ----
    dict(title='Insecurity — Part 1', series='Insecurity', featured=True,
         summary='Part one of our series on insecurity.',
         video_url=FB + '4473850392937341/'),
    dict(title='Insecurity — Part 2', series='Insecurity',
         summary='Part two of our series on insecurity.',
         video_url=FB + '2066494750848995/'),
    dict(title='Insecurity — Part 3', series='Insecurity',
         summary='Part three of our series on insecurity.',
         video_url=FB + '1853434901973483/'),
    dict(title='Insecurity — Part 4', series='Insecurity',
         summary='Part four of our series on insecurity.',
         video_url=FB + '863942246243907/'),
    dict(title='Insecurity — Final Part', series='Insecurity',
         summary='The concluding message in our series on insecurity.',
         video_url=FB + '1242852581275720/'),

    # ---- Short videos from the page ----
    dict(title='Singing and Making Melody in Your Heart',
         scripture='Ephesians 5:19', series='Short Video',
         summary='A short video on singing psalms, hymns and spiritual songs.',
         video_url=FB + '26429943916663465/'),
    dict(title='Whom Ye Shall Fear',
         scripture='Luke 12:5', series='Short Video',
         summary='A short video on the fear of God.',
         video_url=FB + '1184570717185287/'),
    dict(title='To Whom Shall We Go?',
         scripture='John 6:68', series='Short Video',
         summary='A short video on the words of eternal life.',
         video_url=FB + '1151582236717809/'),
    dict(title='God Can Use You', series='Conference Video',
         summary='A word of encouragement from the Soul-Winning & Leadership '
                 'Conference.',
         video_url=FB + '1843992962939070/'),
    dict(title='Fellowship at the Abuja Soul-Winning & Leadership Conference',
         series='Conference Video',
         summary='Fellowship at the conference with Curtis Hall, Denton Bell and '
                 'Pastor Holmes.',
         video_url=FB + '941810358491407/'),
]

VENUE = 'Truth Baptist Church, Nyanya-Abuja'

# Weekly + monthly programme: confirmed directly by the church.
# Annual conferences and camps: these programmes are established, but exact
# dates are announced each year — set them in the admin panel when confirmed.
EVENTS = [
    # ---- WEEKLY (weekday: 0=Mon .. 6=Sun) ----
    dict(title='Sunday School', kind='weekly', weekday=6, start_time='9:00 AM',
         location=VENUE,
         description='Age-graded Bible classes for children, youth and adults.'),
    dict(title='Sunday Morning Worship Service', kind='weekly', weekday=6,
         start_time='10:00 AM', location=VENUE,
         description='Our main worship service — singing, prayer and the preaching '
                     'of God\'s Word.'),
    dict(title='Awana', kind='weekly', weekday=3, start_time='5:00 PM',
         location=VENUE,
         description='Midweek children\'s programme with Bible lessons, Scripture '
                     'memory and games.'),
    dict(title='Bible Study & Prayer Meeting', kind='weekly', weekday=3,
         start_time='6:30 PM', location=VENUE,
         description='Midweek study in the Word together with the prayer meeting.'),
    dict(title='Youth Meeting', kind='weekly', weekday=4, start_time='5:00 PM',
         location=VENUE,
         description='Weekly gathering for teenagers and young adults.'),
    dict(title='Choir Practice', kind='weekly', weekday=5, start_time='9:00 AM',
         location=VENUE,
         description='Rehearsal for Sunday services and special occasions. '
                     'New members welcome.'),
    dict(title='Soulwinning & Visitation', kind='weekly', weekday=5,
         location=VENUE, date_note='Saturdays',
         description='Teams go out across the city to share the Gospel and follow up '
                     'visitors. No experience needed.'),

    # ---- MONTHLY ----
    dict(title="Lord's Supper", kind='monthly', typical_month=None,
         date_note='First Sunday of the month, 5:00 PM', location=VENUE,
         description='The church gathers to remember the Lord\'s death together.'),
    dict(title='House Fellowship', kind='monthly', typical_month=None,
         date_note='Second Sunday of the month, 5:00 PM',
         description='Believers meet in homes across the city for study, prayer '
                     'and fellowship.'),

    # ---- ANNUAL (ordered by the month they normally fall in) ----
    dict(title='National Soul-Winning & Leadership Conference', kind='annual',
         typical_month=4, location=VENUE,
         date_note='dates to be announced',
         description='Our largest gathering of the year, hosted here in Nyanya-Abuja. '
                     'Pastors, workers and members come from churches across Nigeria '
                     'for preaching and practical training in evangelism. Every church '
                     'represented receives a box of Scriptures.'),
    dict(title='National S.M.I.T.E. Youth Camp', kind='annual',
         typical_month=8, location=VENUE,
         date_note='dates to be announced',
         description='A five-day camp training teenagers to run Bible clubs and win '
                     'children to Christ, with afternoons spent putting that training '
                     'to work in the local area. Hosted at Truth Baptist Church.'),
    dict(title='Regional S.M.I.T.E. Camps', kind='annual',
         typical_month=8,
         date_note='dates and venues to be announced',
         description='Regional camps hosted by partnering Independent Baptist churches '
                     'so young people can attend closer to home.'),
    dict(title='Regional Soul-Winning & Leadership Conferences', kind='annual',
         typical_month=10,
         date_note='dates and venues to be announced',
         description='We take the conference to the regions each year, hosted by '
                     'partnering churches around the country.'),
]

STAFF = [
    dict(name='Dr. Mark & Sabrina Holmes',
         role='Missionary & Founder',
         org='FBMI Missionary',
         bio='Serving in West Africa since 2007, Bro. Holmes founded Truth Baptist '
             'Church here in Nyanya-Abuja. He continues to labour in church planting, '
             'Providence Baptist Seminary, the prison ministry, and the conference and '
             'camp work that reaches churches right across Nigeria.',
         photo='staff/mark-sabrina-holmes.jpg',
         newsletter_url='https://fbmi.org/category/prayer-letters/holmes'),

    dict(name='Daniel & Erin Lang',
         role='Missionary',
         org='FBMI Missionary',
         bio='The Lang family serves alongside our church in Abuja, labouring in '
             'discipleship and youth ministry. Bro. Lang teaches at our national '
             'Soul-Winning & Leadership Conference and helps lead our youth conference '
             'work.',
         photo='staff/daniel-erin-lang.jpg',
         newsletter_url='https://fbmi.org/category/prayer-letters/lang'),

    dict(name='Caleb & Emily Christiansen',
         role='Missionary',
         org='FBMI Missionary',
         bio='The Christiansen family serves the Lord in Nigeria in church planting and '
             'local church ministry, having returned to the field to continue the work '
             'God has given them among Nigerian believers.',
         photo='staff/caleb-emily-christiansen.jpg',
         newsletter_url='https://fbmi.org/category/prayer-letters/caleb'),

    dict(name='Justin & Grace Nenge',
         role='Associate Pastor',
         org='',
         bio='Pastor Justin serves alongside Missionary Mark Holmes in the work at '
             'Truth Baptist Church, preaching and teaching regularly in the life of '
             'the church. He has shared the platform at our annual Soul-Winning & '
             'Leadership Conference with visiting preachers from Nigeria and abroad, '
             'and he and Grace travel with the ministry team as the work extends to '
             'churches across the country.',
         photo='staff/justin-grace-nenge.jpg',
         newsletter_url=''),
]



def migrate_sqlite(app):
    """Add any columns introduced after an earlier install (SQLite only).

    SQLAlchemy's create_all() adds new *tables* but never new *columns*, so a
    site that was already seeded needs these applied by hand.
    """
    from sqlalchemy import inspect, text
    uri = app.config['SQLALCHEMY_DATABASE_URI']
    if not uri.startswith('sqlite'):
        print('• Skipping auto-migration (not SQLite) — add new columns manually')
        return

    wanted = {
        'events': [
            ('registration_open', 'BOOLEAN DEFAULT 0'),
            ('fee_per_person', 'INTEGER DEFAULT 0'),
            ('registration_note', 'TEXT'),
            ('kind', "VARCHAR(20) DEFAULT 'once'"),
            ('weekday', 'INTEGER'),
            ('typical_month', 'INTEGER'),
            ('date_note', "VARCHAR(160) DEFAULT ''"),
            ('featured', 'BOOLEAN DEFAULT 0'),
        ],
        'staff': [
            ('org', "VARCHAR(120) DEFAULT ''"),
            ('newsletter_url', "VARCHAR(500) DEFAULT ''"),
            ('profile_url', "VARCHAR(500) DEFAULT ''"),
        ],
        'ministries': [
            ('image_is_logo', 'BOOLEAN DEFAULT 0'),
            ('slug', 'VARCHAR(80)'),
            ('short_label', "VARCHAR(60) DEFAULT ''"),
            ('intro', 'TEXT'),
            ('scripture', "VARCHAR(200) DEFAULT ''"),
            ('image', 'VARCHAR(255)'),
            ('contact_note', "VARCHAR(300) DEFAULT ''"),
            ('link_url', "VARCHAR(500) DEFAULT ''"),
            ('link_label', "VARCHAR(80) DEFAULT ''"),
            ('show_on_home', 'BOOLEAN DEFAULT 1'),
        ],
    }

    insp = inspect(db.engine)
    existing_tables = set(insp.get_table_names())

    # Older installs declared events.starts_on as NOT NULL, which blocks the
    # recurring / dates-TBA events. SQLite cannot relax a column constraint via
    # ALTER, so rebuild the table, preserving every existing row.
    if 'events' in existing_tables:
        cols = insp.get_columns('events')
        starts = next((c for c in cols if c['name'] == 'starts_on'), None)
        if starts is not None and not starts.get('nullable', True):
            keep = [c['name'] for c in cols
                    if c['name'] in {col.name for col in Event.__table__.columns}]
            with db.engine.begin() as conn:
                rows = [dict(r._mapping) for r in
                        conn.execute(text(f"SELECT {', '.join(keep)} FROM events"))]
            Event.__table__.drop(bind=db.engine)      # takes its indexes with it
            Event.__table__.create(bind=db.engine)    # fresh, nullable schema
            # rows come back from raw SQL as strings; the typed insert needs
            # real date/datetime objects
            def _coerce(row):
                out = {}
                for k, v in row.items():
                    col = Event.__table__.columns.get(k)
                    if isinstance(v, str) and col is not None and v:
                        tname = type(col.type).__name__
                        try:
                            if tname == 'Date':
                                v = datetime.strptime(v[:10], '%Y-%m-%d').date()
                            elif tname == 'DateTime':
                                v = datetime.fromisoformat(v)
                        except ValueError:
                            v = None
                    out[k] = v
                return out

            if rows:
                with db.engine.begin() as conn:
                    for r in rows:
                        conn.execute(Event.__table__.insert().values(**_coerce(r)))
            print(f'✓ events table rebuilt to allow recurring events '
                  f'({len(rows)} existing row(s) preserved)')
            insp = inspect(db.engine)
            existing_tables = set(insp.get_table_names())
    changed = 0
    with db.engine.begin() as conn:
        for table, cols in wanted.items():
            if table not in existing_tables:
                continue
            have = {c['name'] for c in insp.get_columns(table)}
            for name, ddl in cols:
                if name not in have:
                    conn.execute(text(f'ALTER TABLE {table} ADD COLUMN {name} {ddl}'))
                    print(f'  + {table}.{name}')
                    changed += 1
    if changed:
        print(f'✓ {changed} new column(s) added to the existing database')
    else:
        print('• Database schema already up to date')

def main():
    app = create_app()
    with app.app_context():
        db.create_all()
        print('✓ Database tables ready')
        migrate_sqlite(app)

        email = os.environ.get('ADMIN_EMAIL', 'truthbaptistabuja@yahoo.com').lower()
        password = os.environ.get('ADMIN_PASSWORD', 'changeme123')

        if not User.query.filter_by(email=email).first():
            u = User(name='Church Administrator', email=email)
            u.set_password(password)
            db.session.add(u)
            db.session.commit()
            print(f'✓ Admin user created: {email}')
            print(f'  Password: {password}')
            print('  ⚠  Sign in and change this password immediately.')
        else:
            print(f'• Admin user already exists: {email}')

        # Idempotent: adds any ministry that isn't already in the database,
        # so re-running seed.py tops up an existing site without duplicating.
        added, skipped = 0, 0
        for i, spec in enumerate(MINISTRIES):
            spec = dict(spec)
            items = spec.pop('items', [])
            slug = Ministry.slugify(spec['name'])
            if Ministry.query.filter_by(slug=slug).first():
                skipped += 1
                continue
            m = Ministry(sort_order=i, slug=slug, published=True,
                         show_on_home=True, **spec)
            db.session.add(m)
            db.session.flush()
            for j, (nm, when, ages, desc) in enumerate(items):
                db.session.add(MinistryItem(
                    ministry_id=m.id, name=nm, meeting_time=when,
                    age_range=ages, description=desc, sort_order=j))
            added += 1
        db.session.commit()
        if added:
            print(f'✓ {added} ministries added ({MinistryItem.query.count()} sub-ministries total)')
        if skipped:
            print(f'• {skipped} ministries already present, left untouched')

        s_added, s_skipped = 0, 0
        for i, spec in enumerate(STAFF):
            if StaffMember.query.filter_by(name=spec['name']).first():
                s_skipped += 1
                continue
            db.session.add(StaffMember(sort_order=i, published=True, **spec))
            s_added += 1
        db.session.commit()
        if s_added:
            print(f'✓ {s_added} leadership entries added')
        if s_skipped:
            print(f'• {s_skipped} leadership entries already present, left untouched')

        v_added, v_skipped = 0, 0
        for spec in FB_VIDEOS:
            if Sermon.query.filter_by(video_url=spec['video_url']).first():
                v_skipped += 1
                continue
            db.session.add(Sermon(preached_on=None, published=True, **spec))
            v_added += 1
        db.session.commit()
        if v_added:
            print(f'✓ {v_added} Facebook video clips added')
        if v_skipped:
            print(f'• {v_skipped} Facebook clips already present, left untouched')

        if Sermon.query.count() == 0:
            db.session.add(Sermon(
                title='The Truth That Sets Free',
                preacher='Truth Baptist Church, Abuja',
                scripture='John 8:31-36', series='Sunday Worship',
                summary='A sample sermon record. Edit or delete this from the admin '
                        'panel, then add your own with a YouTube link or an upload.',
                preached_on=date.today(), featured=True, published=True))
            db.session.commit()
            print('✓ Sample sermon added')

        e_added, e_skipped = 0, 0
        for spec in EVENTS:
            if Event.query.filter_by(title=spec['title']).first():
                e_skipped += 1
                continue
            db.session.add(Event(published=True, **spec))
            e_added += 1
        db.session.commit()
        if e_added:
            print(f'✓ {e_added} events added')
        if e_skipped:
            print(f'• {e_skipped} events already present, left untouched')

        print('\nAll set. Start the site with:  python app.py')
        print('Site:  http://127.0.0.1:5000')
        print('Admin: http://127.0.0.1:5000/admin/login')


if __name__ == '__main__':
    main()
