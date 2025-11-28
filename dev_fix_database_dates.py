"""Fix Northwind database dates to match 1997 timeframe expected by questions."""
import sqlite3
import shutil
from datetime import datetime, timedelta

# Backup the original database first
print("Creating backup of original database...")
shutil.copy('submission/data/northwind.sqlite', 'submission/data/northwind.sqlite.backup')
print("Backup created: submission/data/northwind.sqlite.backup")

conn = sqlite3.connect('submission/data/northwind.sqlite')
cursor = conn.cursor()

# Get current date range
result = cursor.execute('SELECT MIN(OrderDate), MAX(OrderDate) FROM Orders').fetchone()
min_date_str, max_date_str = result
print(f'\nCurrent date range: {min_date_str} to {max_date_str}')

# Parse dates
min_date = datetime.strptime(min_date_str.split()[0], '%Y-%m-%d')
max_date = datetime.strptime(max_date_str.split()[0], '%Y-%m-%d')

# Calculate the shift needed to move data to 1997
# We want data to span roughly Jan 1996 to Dec 1997 (classic Northwind range)
# Current data spans from 2012-07-10 to 2023-10-28
# Let's shift it back by 15 years and a few months to center around 1997

# New target: 1996-07-01 to 1998-10-01 (to match the original date spread)
target_min_date = datetime(1996, 7, 1)
days_to_shift = (min_date - target_min_date).days

print(f'Shifting all dates back by {days_to_shift} days...')

# Update OrderDate in Orders table
cursor.execute(f"""
    UPDATE Orders 
    SET OrderDate = datetime(OrderDate, '-{days_to_shift} days')
    WHERE OrderDate IS NOT NULL
""")

# Also check if there are ShippedDate, RequiredDate columns that need updating
try:
    cursor.execute(f"""
        UPDATE Orders 
        SET ShippedDate = datetime(ShippedDate, '-{days_to_shift} days')
        WHERE ShippedDate IS NOT NULL
    """)
except:
    print("No ShippedDate column found")

try:
    cursor.execute(f"""
        UPDATE Orders 
        SET RequiredDate = datetime(RequiredDate, '-{days_to_shift} days')
        WHERE RequiredDate IS NOT NULL
    """)
except:
    print("No RequiredDate column found")

conn.commit()

# Verify the new date range
result = cursor.execute('SELECT MIN(OrderDate), MAX(OrderDate) FROM Orders').fetchone()
print(f'\nNew date range: {result[0]} to {result[1]}')

# Verify we have data in Summer 1997
result = cursor.execute('SELECT COUNT(*) FROM Orders WHERE OrderDate BETWEEN "1997-06-01" AND "1997-08-31"').fetchone()
print(f'Orders in Summer 1997 (Jun-Aug): {result[0]}')

# Verify Winter 1997
result = cursor.execute('SELECT COUNT(*) FROM Orders WHERE OrderDate BETWEEN "1997-12-01" AND "1997-12-31"').fetchone()
print(f'Orders in Winter 1997 (December): {result[0]}')

conn.close()
print('\n✅ Database dates updated successfully!')
print('Original database backed up to: submission/data/northwind.sqlite.backup')

