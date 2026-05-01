"""Synthetic data generation for all Detective Series cases."""
import logging
from services.sql import execute_sql

logger = logging.getLogger("detective.datagen")


def generate_synthetic_data(client, wh_id):
    """Generate Case 001 - The Spark Trophy synthetic data."""
    import random
    random.seed(42)

    # Check if ALL tables already exist with data
    try:
        result = execute_sql("SELECT COUNT(*) as cnt FROM challenge_reports", client, wh_id)
        res_count = execute_sql("SELECT COUNT(*) as cnt FROM lakeview_residents", client, wh_id)
        if (result and int(result[0]["cnt"]) > 0 and
                res_count and int(res_count[0]["cnt"]) > 100):
            logger.info("Case 001 data already exists, skipping")
            return
    except Exception:
        pass  # Tables don't exist or are incomplete — regenerate

    first_names = ["Ali", "Beatriz", "Charlie", "Diya", "Eric", "Fatima", "Gabriel",
                   "Hana", "Ivan", "Julia", "Kai", "Liam", "Mia", "Noah", "Olivia",
                   "Priya", "Quinn", "Rohan", "Sofia", "Tyler", "Uma", "Victor",
                   "Wei", "Xavier", "Yara", "Zara"]
    last_names = ["Al-Fayed", "Bennett", "Chen", "Dubois", "Esposito", "Fischer",
                  "Gomes", "Harris", "Ibrahim", "Jensen", "Katz", "Lee", "Muller",
                  "Novak", "O''Connor", "Patel", "Quigley", "Rossi", "Santos",
                  "Tanaka", "Urbina", "Vann", "Wu", "Xu", "Young", "Zimmerman"]
    events = ["SQL Optimization", "Python 101", "K-Means Karaoke", "Neural Net Networking",
              "Graph Theory Game Night", "Random Forest Run", "Data Lake Dive", "Cloud Cookout"]
    scooter_colors = ["Neon Blue", "Lime Green", "Spark Orange", "Matte Black", "Cloud White", "Purple Haze"]
    scooter_models = ["Turbo 2000", "EcoGlide", "Zoomer X", "DriftMaster"]

    def gen_ssn():
        return f"{random.randint(100,999)}-{random.randint(10,99)}-{random.randint(1000,9999)}"

    # --- Build data in memory ---
    residents = []
    licenses = []
    event_rows = []
    finance = []
    interviews = []

    # Key characters
    PATSY_ID, PATSY_LID = 9999, 55555
    MASTERMIND_ID, MASTERMIND_LID = 8888, 44444
    TYLER_ID, TYLER_LID = 9984, 55554
    HERRING_ID, HERRING_LID = 7777, 33333
    WITNESS1_ID, WITNESS2_ID = 1001, 1002

    residents.append((PATSY_ID, "Jeremy Bower", "123 Delta Dr", PATSY_LID, gen_ssn(), 45000))
    licenses.append((PATSY_LID, "Lime Green", "Turbo 2000", "JB-1010"))
    event_rows.append((PATSY_ID, "K-Means Karaoke", "2023-10-14", "Checked In"))
    interviews.append((PATSY_ID, "Okay! I took the trophy! But I was hired. Someone transferred 50k to my account yesterday. Search my financial records!"))

    residents.append((MASTERMIND_ID, "Arthur Data", "1 Penthouse View", MASTERMIND_LID, gen_ssn(), 950000))
    licenses.append((MASTERMIND_LID, "Matte Black", "Stealth X", "AD-0001"))
    event_rows.append((MASTERMIND_ID, "Executive Gala", "2023-10-14", "VIP Access"))

    residents.append((TYLER_ID, "Tyler Al-Fayed", "200 OK Blvd", TYLER_LID, gen_ssn(), 55000))
    licenses.append((TYLER_LID, "Lime Green", "EcoGlide", "TA-7469"))
    event_rows.append((TYLER_ID, "K-Means Karaoke", "2023-10-14", "Checked In"))

    residents.append((HERRING_ID, "Reed Hartman", "88 Confusion Ct", HERRING_LID, gen_ssn(), 60000))
    licenses.append((HERRING_LID, "Lime Green", "Turbo 2000", "RH-2020"))
    event_rows.append((HERRING_ID, "Cloud Cookout", "2023-10-14", "Checked In"))
    interviews.append((HERRING_ID, "I own a green scooter, yeah. But I was at the Cloud Cookout all night! Check the event logs!"))

    residents.append((WITNESS1_ID, "Annabel Miller", "404 Not Found Ct", 11111, gen_ssn(), 85000))
    residents.append((WITNESS2_ID, "Morty Schapiro", "200 OK Blvd", 22222, gen_ssn(), 45000))
    interviews.append((WITNESS1_ID, "I saw the thief! They were riding a Lime Green scooter, model Turbo 2000. They were heading to K-Means Karaoke."))
    interviews.append((WITNESS2_ID, "It was chaos. The alarm went off at the Library around 8 PM. I saw a lime green scooter peel out."))

    # Key financial transaction: mastermind pays patsy
    finance.append((MASTERMIND_ID, PATSY_ID, 50000, "2023-10-13", "Consulting Fee"))

    # Generate background residents (500 — enough to require real investigation)
    for i in range(500):
        rid = 20000 + i
        lid = 60000 + i
        fname = random.choice(first_names)
        lname = random.choice(last_names)
        name = f"{fname} {lname}"

        has_scooter = random.random() > 0.2
        if has_scooter:
            color = random.choice(scooter_colors)
            model = random.choice(scooter_models)
            # Prevent accidental lime green Turbo 2000 matches
            if color == "Lime Green" and model == "Turbo 2000":
                model = "EcoGlide"
            plate = f"{fname[0]}{lname[0]}-{random.randint(1000,9999)}"
            licenses.append((lid, color, model, plate))
            residents.append((rid, name, "Lakeview City", lid, gen_ssn(), random.randint(30000, 150000)))
        else:
            residents.append((rid, name, "Lakeview City", None, gen_ssn(), random.randint(30000, 150000)))

        evt = random.choice(events)
        date_str = f"2023-{random.randint(1,12):02d}-{random.randint(1,28):02d}"
        event_rows.append((rid, evt, date_str, "Checked In"))

        if random.random() > 0.95:
            interviews.append((rid, "I didn''t see anything."))

    # Generate background financial noise
    all_rids = [r[0] for r in residents]
    for _ in range(1000):
        sender = random.choice(all_rids)
        receiver = random.choice(all_rids)
        if sender != receiver:
            finance.append((sender, receiver, random.randint(10, 500), "2023-10-10", "Coffee"))

    # --- Create tables and insert data ---
    logger.info("Generating Case 001 data")

    # lakeview_residents
    execute_sql("DROP TABLE IF EXISTS lakeview_residents", client, wh_id)
    execute_sql("""
        CREATE TABLE lakeview_residents (
            person_id INT, name STRING, address STRING,
            license_id INT, ssn STRING, income INT
        )
    """, client, wh_id)
    for i in range(0, len(residents), 200):
        batch = residents[i:i+200]
        vals = ",".join(
            f"({r[0]}, '{r[1]}', '{r[2]}', {r[3] if r[3] is not None else 'NULL'}, '{r[4]}', {r[5]})"
            for r in batch
        )
        execute_sql(f"INSERT INTO lakeview_residents VALUES {vals}", client, wh_id)

    # scooter_licenses
    execute_sql("DROP TABLE IF EXISTS scooter_licenses", client, wh_id)
    execute_sql("""
        CREATE TABLE scooter_licenses (
            license_id INT, scooter_color STRING,
            scooter_model STRING, plate_number STRING
        )
    """, client, wh_id)
    for i in range(0, len(licenses), 200):
        batch = licenses[i:i+200]
        vals = ",".join(f"({l[0]}, '{l[1]}', '{l[2]}', '{l[3]}')" for l in batch)
        execute_sql(f"INSERT INTO scooter_licenses VALUES {vals}", client, wh_id)

    # event_checkins
    execute_sql("DROP TABLE IF EXISTS event_checkins", client, wh_id)
    execute_sql("""
        CREATE TABLE event_checkins (
            person_id INT, event_name STRING,
            date STRING, status STRING
        )
    """, client, wh_id)
    for i in range(0, len(event_rows), 200):
        batch = event_rows[i:i+200]
        vals = ",".join(f"({e[0]}, '{e[1]}', '{e[2]}', '{e[3]}')" for e in batch)
        execute_sql(f"INSERT INTO event_checkins VALUES {vals}", client, wh_id)

    # financial_transactions
    execute_sql("DROP TABLE IF EXISTS financial_transactions", client, wh_id)
    execute_sql("""
        CREATE TABLE financial_transactions (
            sender_id INT, receiver_id INT, amount INT,
            date STRING, description STRING
        )
    """, client, wh_id)
    for i in range(0, len(finance), 200):
        batch = finance[i:i+200]
        vals = ",".join(f"({f[0]}, {f[1]}, {f[2]}, '{f[3]}', '{f[4]}')" for f in batch)
        execute_sql(f"INSERT INTO financial_transactions VALUES {vals}", client, wh_id)

    # witness_interviews
    execute_sql("DROP TABLE IF EXISTS witness_interviews", client, wh_id)
    execute_sql("""
        CREATE TABLE witness_interviews (
            person_id INT, transcript STRING
        )
    """, client, wh_id)
    for i in range(0, len(interviews), 20):
        batch = interviews[i:i+20]
        vals = ",".join(f"({iv[0]}, '{iv[1]}')" for iv in batch)
        execute_sql(f"INSERT INTO witness_interviews VALUES {vals}", client, wh_id)

    # challenge_reports
    execute_sql("DROP TABLE IF EXISTS challenge_reports", client, wh_id)
    execute_sql("""
        CREATE TABLE challenge_reports (
            date STRING, type STRING,
            description STRING, city STRING
        )
    """, client, wh_id)
    execute_sql(
        "INSERT INTO challenge_reports VALUES ('2023-10-14', 'Theft', "
        "'Golden Spark Trophy stolen from Library. Suspect fled on Green Scooter.', 'Lakeview')",
        client, wh_id,
    )

    logger.info("Case 001 data generated")


def generate_case_002_data(client, wh_id):
    """Generate Case 002 - The Impostor Account synthetic data."""
    import random
    random.seed(202)

    # Check if data already exists
    try:
        result = execute_sql("SELECT COUNT(*) as cnt FROM fraud_alerts", client, wh_id)
        cust_count = execute_sql("SELECT COUNT(*) as cnt FROM customers", client, wh_id)
        if (result and int(result[0]["cnt"]) > 0 and
                cust_count and int(cust_count[0]["cnt"]) > 5):
            logger.info("Case 002 data already exists, skipping")
            return
    except Exception:
        pass

    logger.info("Generating Case 002 data")

    # --- merchants (~15 rows) ---
    merchants = [
        ("M001", "Green Bean Organics", "Groceries", "12 Northbank Ave", "Northbank"),
        ("M002", "Page Turner''s Bookshop", "Books", "34 Northbank Ave", "Northbank"),
        ("M003", "Velvet Vine Vegan", "Vegan Restaurant", "56 Northbank Ave", "Northbank"),
        ("M004", "The Tomahawk Grill", "Steakhouse", "78 Southside Rd", "Southside"),
        ("M005", "Hardware Hub", "Hardware Store", "90 Southside Rd", "Southside"),
        ("M006", "ProSport Gear", "Sports Shop", "22 Southside Rd", "Southside"),
        ("M007", "Corner News", "Newsagent", "5 Central Sq", "Central"),
        ("M008", "Bella''s Bakery", "Bakery", "14 Central Sq", "Central"),
        ("M009", "Quick Fuel Station", "Petrol Station", "100 Ring Rd", "Outskirts"),
        ("M010", "Riverside Pharmacy", "Pharmacy", "8 Riverside Walk", "Riverside"),
        ("M011", "Cloud Nine Coffee", "Cafe", "3 Market Lane", "Central"),
        ("M012", "Delta Electronics", "Electronics", "67 Southside Rd", "Southside"),
        ("M013", "Sunrise Dry Cleaners", "Dry Cleaning", "19 Northbank Ave", "Northbank"),
        ("M014", "The Reading Room", "Cafe & Books", "41 Northbank Ave", "Northbank"),
        ("M015", "FreshMart", "Groceries", "55 Central Sq", "Central"),
    ]

    execute_sql("DROP TABLE IF EXISTS merchants", client, wh_id)
    execute_sql("""
        CREATE TABLE merchants (
            merchant_id STRING, name STRING, category STRING,
            address STRING, area STRING
        )
    """, client, wh_id)
    vals = ",".join(f"('{m[0]}', '{m[1]}', '{m[2]}', '{m[3]}', '{m[4]}')" for m in merchants)
    execute_sql(f"INSERT INTO merchants VALUES {vals}", client, wh_id)

    # --- customers (~10 rows) ---
    customers = [
        ("C001", "Nigel Payne", "nigel.payne@email.com", "15 Northbank Ave", "2019-03-12", "Premium", "true"),
        ("C047", "Roland Fink", "roland.fink@email.com", "17 Northbank Ave", "2021-08-05", "Standard", "false"),
        ("C003", "Elena Torres", "elena.torres@deltavaults.com", "42 Central Sq", "2020-01-15", "Staff", "false"),
        ("C004", "Marcus Webb", "marcus.webb@email.com", "16 Northbank Ave", "2022-06-20", "Standard", "false"),
        ("C005", "Sandra Liu", "sandra.liu@techcorp.com", "88 Southside Rd", "2023-11-01", "Standard", "false"),
        ("C006", "Amara Osei", "amara.osei@email.com", "29 Riverside Walk", "2020-04-10", "Premium", "false"),
        ("C007", "Dmitri Volkov", "dmitri.volkov@email.com", "61 Central Sq", "2018-09-22", "Premium", "false"),
        ("C008", "Priya Sharma", "priya.sharma@email.com", "7 Market Lane", "2021-02-14", "Standard", "false"),
        ("C009", "James O''Brien", "james.obrien@email.com", "33 Ring Rd", "2019-11-30", "Standard", "false"),
        ("C010", "Fatima Al-Rashid", "fatima.alrashid@email.com", "50 Northbank Ave", "2022-01-08", "Premium", "false"),
    ]

    execute_sql("DROP TABLE IF EXISTS customers", client, wh_id)
    execute_sql("""
        CREATE TABLE customers (
            customer_id STRING, name STRING, email STRING,
            address STRING, account_since STRING, account_type STRING,
            is_flagged STRING
        )
    """, client, wh_id)
    vals = ",".join(f"('{c[0]}', '{c[1]}', '{c[2]}', '{c[3]}', '{c[4]}', '{c[5]}', '{c[6]}')" for c in customers)
    execute_sql(f"INSERT INTO customers VALUES {vals}", client, wh_id)

    # --- accounts (~10 rows) ---
    accounts = [
        ("ACC001", "C001", "Premium Checking", "12450.00", "2019-03-12", "Active"),
        ("ACC047", "C047", "Standard Checking", "890.50", "2021-08-05", "Active"),
        ("ACC003", "C003", "Staff Account", "5600.00", "2020-01-15", "Active"),
        ("ACC004", "C004", "Standard Checking", "3200.00", "2022-06-20", "Active"),
        ("ACC005", "C005", "Standard Checking", "7800.00", "2023-11-01", "Active"),
        ("ACC006", "C006", "Premium Savings", "28000.00", "2020-04-10", "Active"),
        ("ACC007", "C007", "Premium Checking", "15600.00", "2018-09-22", "Active"),
        ("ACC008", "C008", "Standard Checking", "4100.00", "2021-02-14", "Active"),
        ("ACC009", "C009", "Standard Checking", "2950.00", "2019-11-30", "Active"),
        ("ACC010", "C010", "Premium Savings", "19500.00", "2022-01-08", "Active"),
    ]

    execute_sql("DROP TABLE IF EXISTS accounts", client, wh_id)
    execute_sql("""
        CREATE TABLE accounts (
            account_id STRING, customer_id STRING, account_type STRING,
            balance STRING, opened_date STRING, status STRING
        )
    """, client, wh_id)
    vals = ",".join(f"('{a[0]}', '{a[1]}', '{a[2]}', '{a[3]}', '{a[4]}', '{a[5]}')" for a in accounts)
    execute_sql(f"INSERT INTO accounts VALUES {vals}", client, wh_id)

    # --- transactions (~50 rows) ---
    txns = []
    txn_id = 1

    # Nigel's normal transactions (Jan 5 - Feb 13) on DEV_8847
    nigel_normal = [
        ("ACC001", "M001", "34.50", "2024-01-05", "DEV_8847", "Weekly groceries", "false"),
        ("ACC001", "M002", "22.99", "2024-01-08", "DEV_8847", "Book purchase", "false"),
        ("ACC001", "M003", "28.00", "2024-01-12", "DEV_8847", "Vegan lunch", "false"),
        ("ACC001", "M001", "41.20", "2024-01-15", "DEV_8847", "Weekly groceries", "false"),
        ("ACC001", "M014", "8.50", "2024-01-18", "DEV_8847", "Coffee and pastry", "false"),
        ("ACC001", "M002", "15.99", "2024-01-22", "DEV_8847", "Book purchase", "false"),
        ("ACC001", "M003", "32.00", "2024-01-26", "DEV_8847", "Vegan dinner", "false"),
        ("ACC001", "M001", "38.75", "2024-01-29", "DEV_8847", "Weekly groceries", "false"),
        ("ACC001", "M013", "12.00", "2024-02-01", "DEV_8847", "Dry cleaning", "false"),
        ("ACC001", "M002", "18.50", "2024-02-05", "DEV_8847", "Book purchase", "false"),
        ("ACC001", "M001", "36.90", "2024-02-08", "DEV_8847", "Weekly groceries", "false"),
        ("ACC001", "M003", "25.00", "2024-02-11", "DEV_8847", "Vegan lunch", "false"),
        ("ACC001", "M014", "9.00", "2024-02-13", "DEV_8847", "Coffee", "false"),
    ]
    for t in nigel_normal:
        txns.append((f"TXN{txn_id:04d}", *t))
        txn_id += 1

    # Suspicious transactions on Nigel's account (Feb 14+) from DEV_2277
    suspicious = [
        ("ACC001", "M004", "89.99", "2024-02-14", "DEV_2277", "Steak dinner for two", "true"),
        ("ACC001", "M005", "245.00", "2024-02-15", "DEV_2277", "Power tools purchase", "true"),
        ("ACC001", "M006", "178.50", "2024-02-16", "DEV_2277", "Sports equipment", "true"),
        ("ACC001", "M004", "67.00", "2024-02-18", "DEV_2277", "Lunch special", "true"),
        ("ACC001", "M006", "95.00", "2024-02-20", "DEV_2277", "Running shoes", "true"),
        ("ACC001", "M005", "132.00", "2024-02-22", "DEV_2277", "Hardware supplies", "true"),
        ("ACC001", "M004", "112.50", "2024-02-24", "DEV_2277", "Steak and wine", "true"),
        ("ACC001", "M012", "399.99", "2024-02-26", "DEV_2277", "Bluetooth speaker", "true"),
        ("ACC001", "M006", "210.00", "2024-02-27", "DEV_2277", "Golf clubs", "true"),
    ]
    for t in suspicious:
        txns.append((f"TXN{txn_id:04d}", *t))
        txn_id += 1

    # Roland's normal transactions on ACC047 — same merchants as suspicious
    roland_normal = [
        ("ACC047", "M004", "55.00", "2024-01-10", "DEV_2277", "Steak dinner", "false"),
        ("ACC047", "M005", "89.00", "2024-01-14", "DEV_2277", "DIY supplies", "false"),
        ("ACC047", "M006", "65.00", "2024-01-20", "DEV_2277", "Sports gear", "false"),
        ("ACC047", "M004", "48.00", "2024-01-25", "DEV_2277", "Lunch", "false"),
        ("ACC047", "M009", "45.00", "2024-02-01", "DEV_2277", "Fuel", "false"),
        ("ACC047", "M005", "120.00", "2024-02-07", "DEV_2277", "Toolbox set", "false"),
        ("ACC047", "M006", "72.00", "2024-02-12", "DEV_2277", "Trainers", "false"),
        ("ACC047", "M004", "61.00", "2024-02-19", "DEV_2277", "Steak night", "false"),
    ]
    for t in roland_normal:
        txns.append((f"TXN{txn_id:04d}", *t))
        txn_id += 1

    # Background noise from other customers
    bg_merchants = ["M007", "M008", "M009", "M010", "M011", "M015"]
    bg_accounts = ["ACC003", "ACC004", "ACC005", "ACC006", "ACC007", "ACC008", "ACC009", "ACC010"]
    bg_devices = ["DEV_3301", "DEV_3302", "DEV_3303", "DEV_3304", "DEV_3305", "DEV_3306", "DEV_3307", "DEV_3308"]
    for i in range(20):
        acc = bg_accounts[i % len(bg_accounts)]
        merch = random.choice(bg_merchants)
        amt = f"{random.randint(5, 80)}.{random.randint(0, 99):02d}"
        day = random.randint(1, 28)
        month = random.choice(["01", "02"])
        dev = bg_devices[i % len(bg_devices)]
        txns.append((f"TXN{txn_id:04d}", acc, merch, amt, f"2024-{month}-{day:02d}", dev, "Routine purchase", "false"))
        txn_id += 1

    execute_sql("DROP TABLE IF EXISTS transactions", client, wh_id)
    execute_sql("""
        CREATE TABLE transactions (
            txn_id STRING, account_id STRING, merchant_id STRING,
            amount STRING, txn_date STRING, device_id STRING,
            notes STRING, is_suspicious STRING
        )
    """, client, wh_id)
    for i in range(0, len(txns), 50):
        batch = txns[i:i+50]
        vals = ",".join(
            f"('{t[0]}', '{t[1]}', '{t[2]}', '{t[3]}', '{t[4]}', '{t[5]}', '{t[6]}', '{t[7]}')"
            for t in batch
        )
        execute_sql(f"INSERT INTO transactions VALUES {vals}", client, wh_id)

    # --- device_logins (~20 rows) ---
    logins = [
        # Nigel's legit device
        ("LGN001", "ACC001", "DEV_8847", "2024-01-05 08:12:00", "192.168.1.10", "Northbank"),
        ("LGN002", "ACC001", "DEV_8847", "2024-01-15 09:30:00", "192.168.1.10", "Northbank"),
        ("LGN003", "ACC001", "DEV_8847", "2024-02-01 07:45:00", "192.168.1.10", "Northbank"),
        ("LGN004", "ACC001", "DEV_8847", "2024-02-08 10:20:00", "192.168.1.10", "Northbank"),
        ("LGN005", "ACC001", "DEV_8847", "2024-02-13 08:00:00", "192.168.1.10", "Northbank"),
        # Roland's device on his own account
        ("LGN006", "ACC047", "DEV_2277", "2024-01-10 11:00:00", "10.0.0.47", "Southside"),
        ("LGN007", "ACC047", "DEV_2277", "2024-01-20 14:30:00", "10.0.0.47", "Southside"),
        ("LGN008", "ACC047", "DEV_2277", "2024-02-01 09:15:00", "10.0.0.47", "Southside"),
        ("LGN009", "ACC047", "DEV_2277", "2024-02-12 16:45:00", "10.0.0.47", "Southside"),
        # Roland's device on Nigel's account (the fraud!)
        ("LGN010", "ACC001", "DEV_2277", "2024-02-14 12:10:00", "10.0.0.47", "Southside"),
        ("LGN011", "ACC001", "DEV_2277", "2024-02-16 15:22:00", "10.0.0.47", "Southside"),
        ("LGN012", "ACC001", "DEV_2277", "2024-02-20 10:05:00", "10.0.0.47", "Southside"),
        ("LGN013", "ACC001", "DEV_2277", "2024-02-24 18:30:00", "10.0.0.47", "Southside"),
        ("LGN014", "ACC001", "DEV_2277", "2024-02-27 11:40:00", "10.0.0.47", "Southside"),
        # Background logins
        ("LGN015", "ACC003", "DEV_3301", "2024-01-12 08:00:00", "172.16.0.3", "Central"),
        ("LGN016", "ACC004", "DEV_3302", "2024-01-18 09:00:00", "172.16.0.4", "Northbank"),
        ("LGN017", "ACC006", "DEV_3304", "2024-02-05 13:00:00", "172.16.0.6", "Riverside"),
        ("LGN018", "ACC007", "DEV_3305", "2024-02-10 14:00:00", "172.16.0.7", "Central"),
        ("LGN019", "ACC008", "DEV_3306", "2024-01-28 10:30:00", "172.16.0.8", "Central"),
        ("LGN020", "ACC009", "DEV_3307", "2024-02-15 11:00:00", "172.16.0.9", "Outskirts"),
    ]

    execute_sql("DROP TABLE IF EXISTS device_logins", client, wh_id)
    execute_sql("""
        CREATE TABLE device_logins (
            login_id STRING, account_id STRING, device_id STRING,
            login_time STRING, ip_address STRING, location STRING
        )
    """, client, wh_id)
    vals = ",".join(
        f"('{l[0]}', '{l[1]}', '{l[2]}', '{l[3]}', '{l[4]}', '{l[5]}')"
        for l in logins
    )
    execute_sql(f"INSERT INTO device_logins VALUES {vals}", client, wh_id)

    # --- fraud_alerts (2 rows) ---
    execute_sql("DROP TABLE IF EXISTS fraud_alerts", client, wh_id)
    execute_sql("""
        CREATE TABLE fraud_alerts (
            alert_id STRING, account_id STRING, alert_type STRING,
            alert_date STRING, description STRING, status STRING
        )
    """, client, wh_id)
    execute_sql("""
        INSERT INTO fraud_alerts VALUES
        ('FA001', 'ACC001', 'Unusual Spending Pattern', '2024-02-28',
         'Account ACC001 flagged for sudden shift in spending behaviour. Customer Nigel Payne reports unauthorized purchases at merchants inconsistent with historical profile. Suspicious transactions totalling over 1,500 detected from device DEV_2277 starting 2024-02-14.',
         'Under Investigation'),
        ('FA002', 'ACC006', 'Large Withdrawal', '2024-02-20',
         'Large cash withdrawal of 5,000 from ACC006. Customer confirmed as authorized.',
         'Resolved')
    """, client, wh_id)

    logger.info("Case 002 data generated")


def generate_case_003_data(client, wh_id):
    """Generate Case 003 - The Lakeview Lurgy synthetic data."""
    import random
    random.seed(303)

    # Check if data already exists
    try:
        result = execute_sql("SELECT COUNT(*) as cnt FROM symptom_reports", client, wh_id)
        pt_count = execute_sql("SELECT COUNT(*) as cnt FROM patients", client, wh_id)
        if (result and int(result[0]["cnt"]) > 0 and
                pt_count and int(pt_count[0]["cnt"]) > 10):
            logger.info("Case 003 data already exists, skipping")
            return
    except Exception:
        pass

    logger.info("Generating Case 003 data")

    # --- patients (15 rows) ---
    # 12 sick patients, 3 not sick (attended market but didn't eat at Marcy's)
    # Trial eligible: sick + age 40-75 + no autoimmune = 8
    # Excluded: P003 (age 28), P007 (age 82), P010 (autoimmune=true), P012 (age 34)
    patients = [
        ("P001", "Helen Park", 52, "false", "No significant history"),
        ("P002", "Samuel Green", 65, "false", "Controlled hypertension"),
        ("P003", "Zoe Chen", 28, "false", "Healthy young adult"),             # too young -> excluded
        ("P004", "Michael Torres", 48, "false", "Mild asthma"),
        ("P005", "Ruth Abernathy", 71, "false", "Osteoarthritis"),
        ("P006", "David Okafor", 44, "false", "No significant history"),
        ("P007", "Edna Whitfield", 82, "false", "Cardiac history"),           # too old -> excluded
        ("P008", "Carlos Mendez", 55, "false", "Type 2 diabetes, controlled"),
        ("P009", "Ingrid Larsson", 40, "false", "No significant history"),
        ("P010", "Frank DeLuca", 60, "true", "Rheumatoid arthritis"),         # autoimmune -> excluded
        ("P011", "Nancy Obi", 47, "false", "No significant history"),
        ("P012", "Jake Sullivan", 34, "false", "Healthy young adult"),         # too young -> excluded
        ("P013", "Tomoko Hayashi", 50, "false", "No significant history"),     # not sick (didn't eat at Marcy's)
        ("P014", "Liam Barrett", 62, "false", "Controlled cholesterol"),       # not sick
        ("P015", "Sasha Petrov", 45, "true", "Lupus"),                        # not sick
    ]

    execute_sql("DROP TABLE IF EXISTS patients", client, wh_id)
    execute_sql("""
        CREATE TABLE patients (
            patient_id STRING, name STRING, age INT,
            has_autoimmune_condition BOOLEAN, medical_notes STRING
        )
    """, client, wh_id)
    vals = ",".join(
        f"('{p[0]}', '{p[1]}', {p[2]}, {p[3]}, '{p[4]}')"
        for p in patients
    )
    execute_sql(f"INSERT INTO patients VALUES {vals}", client, wh_id)

    # --- symptom_reports (12 rows) — only the 12 sick patients ---
    symptom_reports = [
        ("SR001", "P001", "2024-03-10", "Nausea, vomiting, abdominal cramps", "38.2", "Moderate", "Onset approx 18h after market visit"),
        ("SR002", "P002", "2024-03-10", "Severe diarrhea, nausea, fever", "38.8", "Severe", "Onset approx 20h after market visit"),
        ("SR003", "P003", "2024-03-10", "Nausea, vomiting, mild fever", "37.9", "Moderate", "Onset approx 16h after market visit"),
        ("SR004", "P004", "2024-03-10", "Abdominal cramps, diarrhea, nausea", "38.1", "Moderate", "Onset approx 22h after market visit"),
        ("SR005", "P005", "2024-03-11", "Vomiting, diarrhea, fatigue", "38.5", "Severe", "Onset approx 30h after market visit"),
        ("SR006", "P006", "2024-03-10", "Nausea, abdominal pain, low fever", "37.8", "Mild", "Onset approx 15h after market visit"),
        ("SR007", "P007", "2024-03-11", "Severe diarrhea, vomiting, dehydration", "39.0", "Severe", "Onset approx 28h after market visit, admitted to ward"),
        ("SR008", "P008", "2024-03-10", "Nausea, vomiting, cramps", "38.3", "Moderate", "Onset approx 19h after market visit"),
        ("SR009", "P009", "2024-03-10", "Abdominal cramps, diarrhea", "38.0", "Moderate", "Onset approx 17h after market visit"),
        ("SR010", "P010", "2024-03-11", "Vomiting, severe cramps, fever", "38.7", "Severe", "Onset approx 32h after market visit, autoimmune complication"),
        ("SR011", "P011", "2024-03-10", "Nausea, diarrhea, headache", "37.9", "Mild", "Onset approx 21h after market visit"),
        ("SR012", "P012", "2024-03-11", "Vomiting, abdominal pain, fatigue", "38.4", "Moderate", "Onset approx 26h after market visit"),
    ]

    execute_sql("DROP TABLE IF EXISTS symptom_reports", client, wh_id)
    execute_sql("""
        CREATE TABLE symptom_reports (
            report_id STRING, patient_id STRING, report_date STRING,
            symptoms STRING, temperature STRING, severity STRING,
            clinical_notes STRING
        )
    """, client, wh_id)
    vals = ",".join(
        f"('{s[0]}', '{s[1]}', '{s[2]}', '{s[3]}', '{s[4]}', '{s[5]}', '{s[6]}')"
        for s in symptom_reports
    )
    execute_sql(f"INSERT INTO symptom_reports VALUES {vals}", client, wh_id)

    # --- food_vendors (6 rows) ---
    food_vendors = [
        ("V001", "Sunny Side Pancakes", "Pancakes and Brunch", "Stall A1", "1", "2024-03-09"),
        ("V002", "Luigi''s Lakeview Pasta", "Fresh Pasta", "Stall A2", "2", "2024-03-09"),
        ("V003", "Green Goddess Salads", "Salads and Wraps", "Stall B1", "3", "2024-03-09"),
        ("V004", "Punjab Palace Curry", "Indian Curry", "Stall B2", "4", "2024-03-09"),
        ("V005", "The Data Drip Cafe", "Coffee and Baked Goods", "Stall C1", "5", "2024-03-09"),
        ("V007", "Marcy''s Meatball Stand", "Meatball Subs", "Stall C2", "7", "2024-03-09"),
    ]

    execute_sql("DROP TABLE IF EXISTS food_vendors", client, wh_id)
    execute_sql("""
        CREATE TABLE food_vendors (
            vendor_id STRING, vendor_name STRING, food_type STRING,
            location STRING, stall_number STRING, event_date STRING
        )
    """, client, wh_id)
    vals = ",".join(
        f"('{v[0]}', '{v[1]}', '{v[2]}', '{v[3]}', '{v[4]}', '{v[5]}')"
        for v in food_vendors
    )
    execute_sql(f"INSERT INTO food_vendors VALUES {vals}", client, wh_id)

    # --- event_attendance (~40 rows) ---
    # ALL 12 sick patients visited V007 (Marcy's)
    # 7 of 12 sick also visited V004 (Punjab Palace) — red herring
    # 2 non-sick patients (P013, P014) attended but did NOT visit Marcy's
    # P015 also attended but not Marcy's
    attendance = []
    att_id = 1

    sick_patients = [f"P{i:03d}" for i in range(1, 13)]
    # Punjab Palace visitors (7 of 12): P001, P002, P004, P006, P008, P009, P011
    punjab_visitors = ["P001", "P002", "P004", "P006", "P008", "P009", "P011"]
    # Luigi's visitors (5 of 12): P001, P003, P005, P007, P012
    luigi_visitors = ["P001", "P003", "P005", "P007", "P012"]
    # Data Drip visitors (4 of 12): P002, P006, P010, P011
    data_drip_visitors = ["P002", "P006", "P010", "P011"]
    # Sunny Side visitors (3 of 12): P003, P009, P012
    sunny_visitors = ["P003", "P009", "P012"]
    # Green Goddess visitors (6 of 12): P001, P004, P005, P008, P010, P011
    green_visitors = ["P001", "P004", "P005", "P008", "P010", "P011"]

    # All 12 sick patients visit Marcy's
    for p in sick_patients:
        attendance.append((f"ATT{att_id:03d}", p, "Lakeview Makers Market", "2024-03-09", "V007"))
        att_id += 1

    # Additional vendor visits for sick patients
    for p in punjab_visitors:
        attendance.append((f"ATT{att_id:03d}", p, "Lakeview Makers Market", "2024-03-09", "V004"))
        att_id += 1
    for p in luigi_visitors:
        attendance.append((f"ATT{att_id:03d}", p, "Lakeview Makers Market", "2024-03-09", "V002"))
        att_id += 1
    for p in data_drip_visitors:
        attendance.append((f"ATT{att_id:03d}", p, "Lakeview Makers Market", "2024-03-09", "V005"))
        att_id += 1
    for p in sunny_visitors:
        attendance.append((f"ATT{att_id:03d}", p, "Lakeview Makers Market", "2024-03-09", "V001"))
        att_id += 1
    for p in green_visitors:
        attendance.append((f"ATT{att_id:03d}", p, "Lakeview Makers Market", "2024-03-09", "V003"))
        att_id += 1

    # Non-sick patients attended market but NOT Marcy's
    # P013 visited Punjab Palace and Green Goddess
    attendance.append((f"ATT{att_id:03d}", "P013", "Lakeview Makers Market", "2024-03-09", "V004"))
    att_id += 1
    attendance.append((f"ATT{att_id:03d}", "P013", "Lakeview Makers Market", "2024-03-09", "V003"))
    att_id += 1
    # P014 visited Luigi's and Data Drip
    attendance.append((f"ATT{att_id:03d}", "P014", "Lakeview Makers Market", "2024-03-09", "V002"))
    att_id += 1
    attendance.append((f"ATT{att_id:03d}", "P014", "Lakeview Makers Market", "2024-03-09", "V005"))
    att_id += 1
    # P015 visited Sunny Side and Punjab Palace
    attendance.append((f"ATT{att_id:03d}", "P015", "Lakeview Makers Market", "2024-03-09", "V001"))
    att_id += 1
    attendance.append((f"ATT{att_id:03d}", "P015", "Lakeview Makers Market", "2024-03-09", "V004"))
    att_id += 1

    execute_sql("DROP TABLE IF EXISTS event_attendance", client, wh_id)
    execute_sql("""
        CREATE TABLE event_attendance (
            attendance_id STRING, patient_id STRING, event_name STRING,
            event_date STRING, vendor_id STRING
        )
    """, client, wh_id)
    for i in range(0, len(attendance), 50):
        batch = attendance[i:i+50]
        vals = ",".join(
            f"('{a[0]}', '{a[1]}', '{a[2]}', '{a[3]}', '{a[4]}')"
            for a in batch
        )
        execute_sql(f"INSERT INTO event_attendance VALUES {vals}", client, wh_id)

    # --- vendor_health_inspections (6 rows) ---
    inspections = [
        ("INS001", "V001", "2024-02-15", "Dr. Kim", "Pass", "All standards met. Clean facility."),
        ("INS002", "V002", "2024-02-15", "Dr. Kim", "Pass", "Minor wear on prep surfaces but within tolerance. Overall clean."),
        ("INS003", "V003", "2024-02-15", "Dr. Kim", "Pass", "Excellent hygiene. Cold chain intact."),
        ("INS004", "V004", "2024-02-15", "Dr. Patel", "Pass", "Good standards. Spice storage well-organised."),
        ("INS005", "V005", "2024-02-15", "Dr. Patel", "Pass", "New vendor. All equipment in good condition."),
        ("INS006", "V007", "2024-02-15", "Dr. Patel", "Conditional Pass", "Temperature control advisory: meat holding temperature observed at 58C, below recommended 63C minimum. Vendor advised to recalibrate warming equipment before next event."),
    ]

    execute_sql("DROP TABLE IF EXISTS vendor_health_inspections", client, wh_id)
    execute_sql("""
        CREATE TABLE vendor_health_inspections (
            inspection_id STRING, vendor_id STRING, inspection_date STRING,
            inspector STRING, result STRING, notes STRING
        )
    """, client, wh_id)
    vals = ",".join(
        f"('{ins[0]}', '{ins[1]}', '{ins[2]}', '{ins[3]}', '{ins[4]}', '{ins[5]}')"
        for ins in inspections
    )
    execute_sql(f"INSERT INTO vendor_health_inspections VALUES {vals}", client, wh_id)

    logger.info("Case 003 data generated")


def generate_case_004_data(client, wh_id):
    """Generate Case 004 - Short Changed synthetic data."""

    # Check if data already exists
    try:
        result = execute_sql("SELECT COUNT(*) as cnt FROM suppliers", client, wh_id)
        po_count = execute_sql("SELECT COUNT(*) as cnt FROM purchase_orders", client, wh_id)
        if (result and int(result[0]["cnt"]) > 0 and
                po_count and int(po_count[0]["cnt"]) > 10):
            logger.info("Case 004 data already exists, skipping")
            return
    except Exception:
        pass

    logger.info("Generating Case 004 data")

    # --- suppliers (6 rows) ---
    execute_sql("DROP TABLE IF EXISTS suppliers", client, wh_id)
    execute_sql("""
        CREATE TABLE IF NOT EXISTS suppliers (
            supplier_id STRING, supplier_name STRING, contact_name STRING,
            region STRING, depot STRING, active BOOLEAN
        )
    """, client, wh_id)
    execute_sql("""
        INSERT INTO suppliers VALUES
        ('S001', 'GadgetWorld Wholesale', 'Keith Barlow', 'Northern Region', 'Northern Depot', true),
        ('S002', 'TechStream Direct', 'Priya Nair', 'Central Region', 'Central Depot', true),
        ('S003', 'ElectroPrime Distribution Ltd', 'Gary Finch', 'Western Region', 'Western Depot', true),
        ('S004', 'HomeStyle Goods Co.', 'Angela Tran', 'Southern Region', 'Southern Depot', true),
        ('S005', 'Spark & Byte Ltd', 'Omar Hussain', 'Eastern Region', 'Eastern Depot', true),
        ('S006', 'Lakeview Print & Paper', 'Donna McLaughlin', 'Central Region', 'Central Depot', true)
    """, client, wh_id)

    # --- products (12 rows) ---
    execute_sql("DROP TABLE IF EXISTS products", client, wh_id)
    execute_sql("""
        CREATE TABLE IF NOT EXISTS products (
            product_id STRING, product_name STRING, category STRING,
            supplier_id STRING, unit_price DOUBLE, sku STRING
        )
    """, client, wh_id)
    execute_sql("""
        INSERT INTO products VALUES
        ('P001', 'UltraSound Pro Headphones', 'Premium Electronics', 'S003', 149.99, 'ELE-USP-001'),
        ('P002', 'ViewMax 4K Tablet', 'Premium Electronics', 'S003', 299.99, 'ELE-VMT-002'),
        ('P003', 'StreamPod Wireless Speaker', 'Premium Electronics', 'S003', 89.99, 'ELE-SWS-003'),
        ('P004', 'ProGrip Gaming Controller', 'Gaming Accessories', 'S001', 49.99, 'GAM-PGC-004'),
        ('P005', 'HyperCable USB-C 3-Pack', 'Cables & Peripherals', 'S002', 9.99, 'CAB-HUC-005'),
        ('P006', 'NanoHub 7-Port USB', 'Cables & Peripherals', 'S002', 29.99, 'CAB-NHU-006'),
        ('P007', 'SmartBlend Food Processor', 'Home Appliances', 'S004', 79.99, 'HOM-SBF-007'),
        ('P008', 'AirFresh Desk Fan', 'Home Appliances', 'S004', 39.99, 'HOM-ADF-008'),
        ('P009', 'BudgetBuds Earphones', 'Budget Electronics', 'S005', 14.99, 'ELE-BBE-009'),
        ('P010', 'PixelSnap Webcam 1080p', 'Budget Electronics', 'S005', 34.99, 'ELE-PSW-010'),
        ('P011', 'Lakeview Notebook A4 (10pk)', 'Stationery', 'S006', 6.99, 'STA-LNA-011'),
        ('P012', 'ColourBright Marker Set', 'Stationery', 'S006', 4.99, 'STA-CBM-012')
    """, client, wh_id)

    # --- purchase_orders (24 rows) ---
    execute_sql("DROP TABLE IF EXISTS purchase_orders", client, wh_id)
    execute_sql("""
        CREATE TABLE IF NOT EXISTS purchase_orders (
            order_id STRING, supplier_id STRING, product_id STRING,
            order_date STRING, quantity_ordered INT, unit_price DOUBLE, order_value DOUBLE
        )
    """, client, wh_id)
    execute_sql("""
        INSERT INTO purchase_orders VALUES
        ('PO001', 'S003', 'P001', '2024-01-05', 100, 149.99, 14999.00),
        ('PO002', 'S003', 'P002', '2024-01-12', 50, 299.99, 14999.50),
        ('PO003', 'S003', 'P003', '2024-01-19', 80, 89.99, 7199.20),
        ('PO004', 'S003', 'P001', '2024-02-02', 120, 149.99, 17998.80),
        ('PO005', 'S003', 'P002', '2024-02-09', 40, 299.99, 11999.60),
        ('PO006', 'S003', 'P003', '2024-02-16', 100, 89.99, 8999.00),
        ('PO007', 'S003', 'P001', '2024-03-01', 80, 149.99, 11999.20),
        ('PO008', 'S003', 'P002', '2024-03-08', 60, 299.99, 17999.40),
        ('PO009', 'S001', 'P004', '2024-01-08', 200, 49.99, 9998.00),
        ('PO010', 'S001', 'P004', '2024-02-05', 180, 49.99, 8998.20),
        ('PO011', 'S002', 'P005', '2024-01-10', 300, 9.99, 2997.00),
        ('PO012', 'S002', 'P006', '2024-01-18', 150, 29.99, 4498.50),
        ('PO013', 'S002', 'P005', '2024-02-12', 250, 9.99, 2497.50),
        ('PO014', 'S002', 'P006', '2024-02-20', 100, 29.99, 2999.00),
        ('PO015', 'S004', 'P007', '2024-01-15', 100, 79.99, 7999.00),
        ('PO016', 'S004', 'P008', '2024-01-22', 120, 39.99, 4798.80),
        ('PO017', 'S004', 'P007', '2024-02-15', 90, 79.99, 7199.10),
        ('PO018', 'S004', 'P008', '2024-02-22', 110, 39.99, 4398.90),
        ('PO019', 'S005', 'P009', '2024-01-09', 400, 14.99, 5996.00),
        ('PO020', 'S005', 'P010', '2024-01-25', 120, 34.99, 4198.80),
        ('PO021', 'S005', 'P009', '2024-02-08', 350, 14.99, 5246.50),
        ('PO022', 'S005', 'P010', '2024-02-18', 100, 34.99, 3499.00),
        ('PO023', 'S006', 'P011', '2024-01-11', 500, 6.99, 3495.00),
        ('PO024', 'S006', 'P012', '2024-02-01', 300, 4.99, 1497.00)
    """, client, wh_id)

    # --- delivery_receipts (24 rows) ---
    execute_sql("DROP TABLE IF EXISTS delivery_receipts", client, wh_id)
    execute_sql("""
        CREATE TABLE IF NOT EXISTS delivery_receipts (
            receipt_id STRING, order_id STRING, supplier_id STRING, product_id STRING,
            delivery_date STRING, quantity_received INT, delivering_depot STRING
        )
    """, client, wh_id)
    execute_sql("""
        INSERT INTO delivery_receipts VALUES
        ('DR001', 'PO001', 'S003', 'P001', '2024-01-08', 87, 'Western Depot'),
        ('DR002', 'PO002', 'S003', 'P002', '2024-01-15', 43, 'Western Depot'),
        ('DR003', 'PO003', 'S003', 'P003', '2024-01-22', 69, 'Western Depot'),
        ('DR004', 'PO004', 'S003', 'P001', '2024-02-05', 104, 'Western Depot'),
        ('DR005', 'PO005', 'S003', 'P002', '2024-02-12', 34, 'Western Depot'),
        ('DR006', 'PO006', 'S003', 'P003', '2024-02-19', 88, 'Western Depot'),
        ('DR007', 'PO007', 'S003', 'P001', '2024-03-04', 68, 'Western Depot'),
        ('DR008', 'PO008', 'S003', 'P002', '2024-03-11', 52, 'Western Depot'),
        ('DR009', 'PO009', 'S001', 'P004', '2024-01-11', 200, 'Northern Depot'),
        ('DR010', 'PO010', 'S001', 'P004', '2024-02-08', 180, 'Northern Depot'),
        ('DR011', 'PO011', 'S002', 'P005', '2024-01-13', 300, 'Central Depot'),
        ('DR012', 'PO012', 'S002', 'P006', '2024-01-21', 150, 'Central Depot'),
        ('DR013', 'PO013', 'S002', 'P005', '2024-02-15', 250, 'Central Depot'),
        ('DR014', 'PO014', 'S002', 'P006', '2024-02-23', 100, 'Central Depot'),
        ('DR015', 'PO015', 'S004', 'P007', '2024-01-18', 100, 'Southern Depot'),
        ('DR016', 'PO016', 'S004', 'P008', '2024-01-25', 120, 'Southern Depot'),
        ('DR017', 'PO017', 'S004', 'P007', '2024-02-18', 90, 'Southern Depot'),
        ('DR018', 'PO018', 'S004', 'P008', '2024-02-25', 110, 'Southern Depot'),
        ('DR019', 'PO019', 'S005', 'P009', '2024-01-12', 400, 'Eastern Depot'),
        ('DR020', 'PO020', 'S005', 'P010', '2024-01-28', 119, 'Eastern Depot'),
        ('DR021', 'PO021', 'S005', 'P009', '2024-02-11', 350, 'Eastern Depot'),
        ('DR022', 'PO022', 'S005', 'P010', '2024-02-21', 100, 'Eastern Depot'),
        ('DR023', 'PO023', 'S006', 'P011', '2024-01-14', 500, 'Central Depot'),
        ('DR024', 'PO024', 'S006', 'P012', '2024-02-04', 300, 'Central Depot')
    """, client, wh_id)

    # --- inventory_snapshots (12 rows) ---
    execute_sql("DROP TABLE IF EXISTS inventory_snapshots", client, wh_id)
    execute_sql("""
        CREATE TABLE IF NOT EXISTS inventory_snapshots (
            snapshot_id STRING, product_id STRING, snapshot_date STRING,
            stock_source STRING, units INT
        )
    """, client, wh_id)
    execute_sql("""
        INSERT INTO inventory_snapshots VALUES
        ('SNP001', 'P001', '2024-03-15', 'System (Purchase Orders)', 280),
        ('SNP002', 'P002', '2024-03-15', 'System (Purchase Orders)', 150),
        ('SNP003', 'P003', '2024-03-15', 'System (Purchase Orders)', 200),
        ('SNP004', 'P004', '2024-03-15', 'System (Purchase Orders)', 380),
        ('SNP005', 'P005', '2024-03-15', 'System (Purchase Orders)', 550),
        ('SNP006', 'P006', '2024-03-15', 'System (Purchase Orders)', 250),
        ('SNP007', 'P007', '2024-03-15', 'System (Purchase Orders)', 190),
        ('SNP008', 'P008', '2024-03-15', 'System (Purchase Orders)', 230),
        ('SNP009', 'P009', '2024-03-15', 'System (Purchase Orders)', 750),
        ('SNP010', 'P010', '2024-03-15', 'System (Purchase Orders)', 220),
        ('SNP011', 'P011', '2024-03-15', 'System (Purchase Orders)', 500),
        ('SNP012', 'P012', '2024-03-15', 'System (Purchase Orders)', 300)
    """, client, wh_id)

    # --- customer_reviews (25 rows) ---
    execute_sql("DROP TABLE IF EXISTS customer_reviews", client, wh_id)
    execute_sql("""
        CREATE TABLE IF NOT EXISTS customer_reviews (
            review_id STRING, product_id STRING, review_date STRING,
            rating INT, review_text STRING
        )
    """, client, wh_id)
    execute_sql("""
        INSERT INTO customer_reviews VALUES
        ('RV001', 'P001', '2024-02-10', 5, 'Superb sound quality, best headphones I have owned.'),
        ('RV002', 'P001', '2024-02-18', 1, 'Went to buy these but shelves were empty. Website said in stock but store didn''t have any.'),
        ('RV003', 'P001', '2024-03-05', 2, 'Out of stock every time I visit. Very frustrating.'),
        ('RV004', 'P002', '2024-01-20', 5, 'Brilliant tablet, crisp display and fast performance.'),
        ('RV005', 'P002', '2024-02-14', 1, 'Tried to buy this three times now — always out of stock. Poor stock management.'),
        ('RV006', 'P002', '2024-03-01', 2, 'Website said in stock but store didn''t have any. Wasted a trip.'),
        ('RV007', 'P003', '2024-01-25', 4, 'Great little speaker for the price. Good bass.'),
        ('RV008', 'P003', '2024-02-20', 1, 'Shelves were empty again. This is the third time — what is going on with stock?'),
        ('RV009', 'P003', '2024-03-10', 3, 'Sound is decent but had to wait weeks for it to come back in stock.'),
        ('RV010', 'P004', '2024-01-15', 5, 'Excellent gaming controller, responsive and comfortable.'),
        ('RV011', 'P004', '2024-02-12', 4, 'Good build quality and always available in store.'),
        ('RV012', 'P005', '2024-01-22', 5, 'Great value cables, charge fast and well made.'),
        ('RV013', 'P005', '2024-02-28', 4, 'Reliable USB-C cables. No complaints.'),
        ('RV014', 'P006', '2024-01-30', 5, 'Handy USB hub, works perfectly with my laptop.'),
        ('RV015', 'P006', '2024-03-05', 4, 'Solid product, good number of ports.'),
        ('RV016', 'P007', '2024-02-01', 5, 'Love this food processor. Makes meal prep so easy.'),
        ('RV017', 'P007', '2024-03-02', 4, 'Powerful motor, easy to clean. Recommended.'),
        ('RV018', 'P008', '2024-01-28', 4, 'Quiet desk fan, good for the office.'),
        ('RV019', 'P008', '2024-02-15', 5, 'Best desk fan I have bought. Very quiet and powerful.'),
        ('RV020', 'P009', '2024-01-18', 4, 'Decent earphones for the price. Good for commuting.'),
        ('RV021', 'P009', '2024-02-22', 3, 'Sound quality is okay, nothing special but fair for the price.'),
        ('RV022', 'P010', '2024-02-05', 5, 'Sharp webcam image, great for video calls.'),
        ('RV023', 'P010', '2024-03-08', 4, 'Good webcam, easy plug and play setup.'),
        ('RV024', 'P011', '2024-01-20', 5, 'Nice quality notebooks, good paper weight.'),
        ('RV025', 'P012', '2024-02-10', 4, 'Vibrant colours, kids love these markers.')
    """, client, wh_id)

    logger.info("Case 004 data generated")


def generate_case_005_data(client, wh_id):
    """Generate Case 005 - The Defective Delivery synthetic data."""
    try:
        result = execute_sql("SELECT COUNT(*) as cnt FROM component_suppliers", client, wh_id)
        if result and int(result[0]["cnt"]) > 0:
            logger.info("Case 005 data already exists, skipping")
            return
    except Exception:
        pass

    logger.info("Generating Case 005 data")

    # --- component_suppliers (5 rows) ---
    execute_sql("DROP TABLE IF EXISTS component_suppliers", client, wh_id)
    execute_sql("""
        CREATE TABLE IF NOT EXISTS component_suppliers (
            supplier_id STRING, supplier_name STRING, contact_name STRING,
            location STRING, onboarded STRING, active BOOLEAN
        )
    """, client, wh_id)
    execute_sql("""
        INSERT INTO component_suppliers VALUES
        ('CS001', 'CapTech Industries', 'Sandra Powell', 'Midlands Industrial Park', '2019-03-01', true),
        ('CS002', 'Volt-X Components', 'Terrence Hollis', 'Western Technology Zone', '2024-01-15', true),
        ('CS003', 'PrecisionParts Co.', 'Yuki Tanaka', 'Northern Manufacturing Hub', '2020-06-10', true),
        ('CS004', 'SteelCore Fabrications', 'Babatunde Osei', 'Eastern Logistics Centre', '2018-11-22', true),
        ('CS005', 'Lakeview Mouldings Ltd', 'Cath Devereux', 'Central Business Park', '2021-04-05', true)
    """, client, wh_id)

    # --- components (6 rows) ---
    execute_sql("DROP TABLE IF EXISTS components", client, wh_id)
    execute_sql("""
        CREATE TABLE IF NOT EXISTS components (
            component_id STRING, component_name STRING, component_type STRING,
            supplier_id STRING, unit_cost DOUBLE, sku STRING
        )
    """, client, wh_id)
    execute_sql("""
        INSERT INTO components VALUES
        ('C001', 'StabCap 47uF Capacitor', 'Capacitor', 'CS001', 0.18, 'CAP-SC47-001'),
        ('C002', 'MicroCap C3 Capacitor (47uF)', 'Capacitor', 'CS002', 0.14, 'CAP-MC3-002'),
        ('C003', 'ARM32 Microcontroller Unit', 'Microcontroller', 'CS003', 4.20, 'MCU-ARM-003'),
        ('C004', 'SteelCore Chassis Frame', 'Chassis', 'CS004', 2.80, 'CHS-SC-004'),
        ('C005', 'Polycarbonate Housing Shell', 'Housing', 'CS005', 1.10, 'HSG-PC-005'),
        ('C006', 'USB-C Power Connector', 'Connector', 'CS003', 0.55, 'CON-UC-006')
    """, client, wh_id)

    # --- batches (8 rows) ---
    execute_sql("DROP TABLE IF EXISTS batches", client, wh_id)
    execute_sql("""
        CREATE TABLE IF NOT EXISTS batches (
            batch_id STRING, product_name STRING, production_date STRING,
            line_id STRING, quantity_produced INT, quantity_shipped INT,
            destination STRING, status STRING
        )
    """, client, wh_id)
    execute_sql("""
        INSERT INTO batches VALUES
        ('LC-7735', 'SmartSensor Pro v2', '2024-01-05', 'LINE-A', 500, 498, 'Delta Logistics Ltd', 'Released'),
        ('LC-7736', 'SmartSensor Pro v2', '2024-01-12', 'LINE-B', 480, 480, 'Northgate Distribution', 'Released'),
        ('LC-7737', 'SmartSensor Pro v2', '2024-01-19', 'LINE-A', 510, 509, 'Lakeview Direct Retail', 'Released'),
        ('LC-7738', 'SmartSensor Pro v2', '2024-01-26', 'LINE-B', 495, 495, 'MegaMart Industrial', 'Released'),
        ('LC-7739', 'SmartSensor Pro v2', '2024-02-02', 'LINE-A', 500, 499, 'Delta Logistics Ltd', 'Released'),
        ('LC-7740', 'SmartSensor Pro v2', '2024-02-09', 'LINE-B', 490, 490, 'Northgate Distribution', 'Released'),
        ('LC-7741', 'SmartSensor Pro v2', '2024-02-16', 'LINE-A', 200, 200, 'MegaMart Industrial', 'Recalled'),
        ('LC-7742', 'SmartSensor Pro v2', '2024-02-23', 'LINE-B', 480, 477, 'Lakeview Direct Retail', 'Released')
    """, client, wh_id)

    # --- component_usage (40 rows) ---
    execute_sql("DROP TABLE IF EXISTS component_usage", client, wh_id)
    execute_sql("""
        CREATE TABLE IF NOT EXISTS component_usage (
            usage_id STRING, batch_id STRING, component_id STRING,
            quantity_used INT, received_date STRING
        )
    """, client, wh_id)

    usage_rows = []
    cu_id = 1
    for batch in ['LC-7735', 'LC-7736', 'LC-7737', 'LC-7738']:
        cap_id, recv = 'C001', '2024-01-02'
        for comp, qty in [('cap', 500), ('C003', 500), ('C004', 500), ('C005', 500), ('C006', 1000)]:
            cid = cap_id if comp == 'cap' else comp
            usage_rows.append(f"('CU{cu_id:03d}', '{batch}', '{cid}', {qty}, '{recv}')")
            cu_id += 1
    for batch in ['LC-7739', 'LC-7740', 'LC-7741', 'LC-7742']:
        cap_id, recv = 'C002', '2024-02-01'
        for comp, qty in [('cap', 500), ('C003', 500), ('C004', 500), ('C005', 500), ('C006', 1000)]:
            cid = cap_id if comp == 'cap' else comp
            usage_rows.append(f"('CU{cu_id:03d}', '{batch}', '{cid}', {qty}, '{recv}')")
            cu_id += 1

    execute_sql(f"INSERT INTO component_usage VALUES {', '.join(usage_rows[:20])}", client, wh_id)
    execute_sql(f"INSERT INTO component_usage VALUES {', '.join(usage_rows[20:])}", client, wh_id)

    # --- production_runs (8 rows) ---
    execute_sql("DROP TABLE IF EXISTS production_runs", client, wh_id)
    execute_sql("""
        CREATE TABLE IF NOT EXISTS production_runs (
            run_id STRING, batch_id STRING, line_id STRING, operator_id STRING,
            start_time STRING, end_time STRING, qc_result STRING, sensor_data STRING
        )
    """, client, wh_id)
    execute_sql("""
        INSERT INTO production_runs VALUES
        ('RUN001', 'LC-7735', 'LINE-A', 'OP-101', '2024-01-05 06:00', '2024-01-05 14:00', 'Pass', '{"voltage_avg": 12.1, "voltage_min": 11.4, "temp_celsius": 37, "throughput_upm": 19.8}'),
        ('RUN002', 'LC-7736', 'LINE-B', 'OP-102', '2024-01-12 06:00', '2024-01-12 14:00', 'Pass', '{"voltage_avg": 12.3, "voltage_min": 11.6, "temp_celsius": 38, "throughput_upm": 20.1}'),
        ('RUN003', 'LC-7737', 'LINE-A', 'OP-101', '2024-01-19 06:00', '2024-01-19 14:00', 'Pass', '{"voltage_avg": 12.0, "voltage_min": 11.2, "temp_celsius": 39, "throughput_upm": 19.5}'),
        ('RUN004', 'LC-7738', 'LINE-B', 'OP-102', '2024-01-26 06:00', '2024-01-26 14:00', 'Pass', '{"voltage_avg": 12.2, "voltage_min": 11.5, "temp_celsius": 37, "throughput_upm": 20.3}'),
        ('RUN005', 'LC-7739', 'LINE-A', 'OP-101', '2024-02-02 06:00', '2024-02-02 14:00', 'Pass', '{"voltage_avg": 11.6, "voltage_min": 10.1, "temp_celsius": 40, "throughput_upm": 19.2}'),
        ('RUN006', 'LC-7740', 'LINE-B', 'OP-102', '2024-02-09 06:00', '2024-02-09 14:00', 'Pass', '{"voltage_avg": 11.4, "voltage_min": 10.3, "temp_celsius": 41, "throughput_upm": 18.9}'),
        ('RUN007', 'LC-7741', 'LINE-A', 'OP-101', '2024-02-16 06:00', '2024-02-16 14:00', 'Pass', '{"voltage_avg": 10.8, "voltage_min": 8.2, "temp_celsius": 44, "throughput_upm": 18.1}'),
        ('RUN008', 'LC-7742', 'LINE-B', 'OP-102', '2024-02-23 06:00', '2024-02-23 14:00', 'Pass', '{"voltage_avg": 11.3, "voltage_min": 10.0, "temp_celsius": 41, "throughput_upm": 19.0}')
    """, client, wh_id)

    # --- defect_reports (4 rows) ---
    execute_sql("DROP TABLE IF EXISTS defect_reports", client, wh_id)
    execute_sql("""
        CREATE TABLE IF NOT EXISTS defect_reports (
            report_id STRING, batch_id STRING, report_date STRING,
            reported_by STRING, units_returned INT, defect_type STRING,
            defect_description STRING
        )
    """, client, wh_id)
    execute_sql("""
        INSERT INTO defect_reports VALUES
        ('DF001', 'LC-7741', '2024-03-01', 'MegaMart Industrial', 47, 'Component failure under sustained load', '47 of 200 units returned. Voltage instability causing sensor lockup under sustained operation.'),
        ('DF002', 'LC-7736', '2024-01-20', 'Northgate Distribution', 2, 'Cosmetic - housing scratch', 'Transit damage. No functional defect.'),
        ('DF003', 'LC-7737', '2024-01-28', 'Lakeview Direct Retail', 1, 'Cosmetic - incorrect label', 'Serial number label upside down. Cosmetic only.'),
        ('DF004', 'LC-7738', '2024-02-05', 'MegaMart Industrial', 3, 'Packaging damage', 'Damaged packaging. Forklift impact in transit. No manufacturing fault.')
    """, client, wh_id)

    logger.info("Case 005 data generated")
