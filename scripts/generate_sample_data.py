#!/usr/bin/env python3
"""Sample Data Generator (idempotent & append-friendly)

Goals:
1. Safe to run multiple times without duplicating existing (store, product, date) rows.
2. Append ONLY new future dates beyond the latest existing SalesData.date (default mode).
3. Optional full regen window when explicitly forced.
4. Deterministic option via RANDOM SEED for reproducible test fixtures.

Environment Variables (optional):
    SAMPLE_DATA_DAYS=365            # Historical window length when forcing full window
    SAMPLE_DATA_FORCE_FULL=false    # true to regenerate a trailing window ending today
    SAMPLE_DATA_SEED=123            # integer seed for deterministic random generation
    SAMPLE_DATA_EXPORT=1000         # number of rows to export to CSV (default 1000)

Behavior:
    - Default (SAMPLE_DATA_FORCE_FULL != true): determine the max existing SalesData.date;
        start generating at (max_date + 1) up to today inclusive.
    - If no existing data, generate initial window of SAMPLE_DATA_DAYS ending today.
    - Full mode ignores existing rows and attempts to backfill the trailing window; existing
        rows are skipped silently via ignore_conflicts (still safe), but this mode can be
        slower and is intended for reset scenarios.
"""

import os
import sys
import django
import csv
import math
import random
from datetime import datetime, timedelta, date
from decimal import Decimal

# Setup Django environment (works both locally and in Docker)
# Add project root (parent of this "scripts" folder) to sys.path
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'smartinventory.settings')
django.setup()

from apps.core.models import Store, Product
from apps.data_management.models import SalesData

# ---------------------------------------------------------------------------
# Configuration via environment
# ---------------------------------------------------------------------------
SAMPLE_DATA_DAYS = int(os.getenv('SAMPLE_DATA_DAYS', '365'))
SAMPLE_DATA_FORCE_FULL = os.getenv('SAMPLE_DATA_FORCE_FULL', 'false').lower() == 'true'
SAMPLE_DATA_SEED = os.getenv('SAMPLE_DATA_SEED')
SAMPLE_DATA_EXPORT = int(os.getenv('SAMPLE_DATA_EXPORT', '1000'))

if SAMPLE_DATA_SEED is not None:
    try:
        random.seed(int(SAMPLE_DATA_SEED))
        print(f"[sample-data] Using deterministic seed {SAMPLE_DATA_SEED}")
    except ValueError:
        print(f"[sample-data] Invalid SAMPLE_DATA_SEED value '{SAMPLE_DATA_SEED}', ignoring")


def generate_stores(num_stores=10):
    """Generate sample stores"""
    stores = []
    for i in range(1, num_stores + 1):
        store_id = f"STORE{i:03d}"
        store, created = Store.objects.get_or_create(
            store_id=store_id,
            defaults={
                'name': f"Store {i}",
                'location': f"City {i}, State {i % 5 + 1}",
                'is_active': True
            }
        )
        stores.append(store)
        if created:
            print(f"Created store: {store_id}")

    return stores


def generate_products(num_products=50):
    """Generate sample products"""
    categories = ['Electronics', 'Clothing', 'Home', 'Sports', 'Books', 'Toys']
    brands = ['BrandA', 'BrandB', 'BrandC', 'BrandD', 'BrandE']

    products = []
    for i in range(1, num_products + 1):
        sku_id = f"SKU{i:04d}"
        product, created = Product.objects.get_or_create(
            sku_id=sku_id,
            defaults={
                'name': f"Product {i}",
                'category': random.choice(categories),
                'brand': random.choice(brands),
                'is_active': True
            }
        )
        products.append(product)
        if created:
            print(f"Created product: {sku_id}")

    return products


def determine_date_range(days: int) -> tuple[date, date]:
    """Determine start and end date based on existing data and mode.

    Returns (start_date, end_date) inclusive.
    """
    today = date.today()
    if SAMPLE_DATA_FORCE_FULL:
        return today - timedelta(days=days), today
    # Append-only mode: find max existing date
    max_row = SalesData.objects.order_by('-date').only('date').first()
    if max_row is None:
        return today - timedelta(days=days), today
    append_start = max_row.date + timedelta(days=1)
    if append_start > today:
        return today, today  # Nothing new to add
    return append_start, today


def generate_sales_data(stores, products, days=365):
    """Generate sales data over computed date range (append or full)."""
    start_date, end_date = determine_date_range(days)
    total_days = (end_date - start_date).days + 1
    if total_days <= 0:
        print("[sample-data] No new dates to generate (already up-to-date).")
        return 0

    mode = "FULL" if SAMPLE_DATA_FORCE_FULL else "APPEND"
    print(f"[sample-data] Mode={mode} Generating from {start_date} to {end_date} ({total_days} days)")

    created_count = 0
    batch_size = 1000
    batch: list[SalesData] = []

    for day_offset in range(total_days):
        current_date = start_date + timedelta(days=day_offset)

        # Skip some days randomly to simulate realistic data gaps
        if random.random() < 0.05:  # 5% chance of no sales
            continue

        # Generate seasonal patterns
        day_of_year = current_date.timetuple().tm_yday
        seasonal_multiplier = 1 + 0.3 * math.sin(2 * math.pi * day_of_year / 365)

        # Weekend effect
        weekend_multiplier = 1.2 if current_date.weekday() >= 5 else 1.0

        for store in stores:
            # Each store sells subset of products
            store_products = random.sample(products, random.randint(20, 40))

            for product in store_products:
                # Skip some product-store combinations randomly
                if random.random() < 0.3:
                    continue

                # Generate base sales pattern
                base_sales = random.uniform(1, 20)

                # Apply seasonal and weekend effects
                sales = base_sales * seasonal_multiplier * weekend_multiplier

                # Add some randomness
                sales += random.gauss(0, 2)
                sales = max(0, sales)  # Ensure non-negative

                # Generate price with some variation
                base_price = random.uniform(10, 100)
                price_variation = random.uniform(0.9, 1.1)
                price = base_price * price_variation

                # Promotions (10% chance)
                promotions_flag = random.random() < 0.1
                if promotions_flag:
                    sales *= random.uniform(1.2, 1.8)  # Promotion boost
                    price *= random.uniform(0.8, 0.95)  # Discount

                # Inventory levels
                on_hand = random.randint(0, 200)

                # Create sales record
                sales_data = SalesData(
                    store=store,
                    product=product,
                    date=current_date,
                    sales=Decimal(str(round(sales, 2))),
                    price=Decimal(str(round(price, 2))),
                    on_hand=on_hand,
                    promotions_flag=promotions_flag
                )

                batch.append(sales_data)

                # Bulk create when batch is full
                if len(batch) >= batch_size:
                    try:
                        inserted = SalesData.objects.bulk_create(batch, ignore_conflicts=True)
                        # inserted may omit conflicted rows; count actual inserted
                        created_count += len(inserted)
                        print(f"[sample-data] Inserted total {created_count} rows so far...")
                        batch = []
                    except Exception as e:
                        print(f"[sample-data] Error creating batch: {e}")
                        batch = []

    # Create remaining records
    if batch:
        try:
            inserted = SalesData.objects.bulk_create(batch, ignore_conflicts=True)
            created_count += len(inserted)
        except Exception as e:
            print(f"[sample-data] Error creating final batch: {e}")

    print(f"[sample-data] Total new sales rows inserted: {created_count}")
    return created_count


def export_sample_csv(filename='sample_sales_data.csv', num_records=1000):
    """Export sample data to CSV file"""
    print(f"Exporting {num_records} sample records to {filename}...")

    # Get some sample data
    sample_data = SalesData.objects.select_related('store', 'product')[:num_records]

    with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
        writer = csv.writer(csvfile)

        # Write header
        writer.writerow([
            'date', 'store_id', 'sku_id', 'sales', 'price',
            'on_hand', 'promotions_flag'
        ])

        # Write data
        for record in sample_data:
            writer.writerow([
                record.date.strftime('%Y-%m-%d'),
                record.store.store_id,
                record.product.sku_id,
                float(record.sales),
                float(record.price),
                record.on_hand,
                1 if record.promotions_flag else 0
            ])

    print(f"Sample CSV exported to {filename}")


def main():
    """Main function to generate all sample data"""
    print("Starting sample data generation...")

    # Generate stores and products
    stores = generate_stores(num_stores=10)
    products = generate_products(num_products=50)

    print(f"Generated {len(stores)} stores and {len(products)} products")

    # Generate sales data for last year
    sales_count = generate_sales_data(stores, products, days=SAMPLE_DATA_DAYS)

    # Export sample CSV
    export_sample_csv('sample_sales_data.csv', num_records=SAMPLE_DATA_EXPORT)

    print("\nSample data generation completed!")
    print(f"- {len(stores)} stores")
    print(f"- {len(products)} products")
    print(f"- {sales_count} new sales records inserted")
    print("- sample_sales_data.csv exported for demo uploads")


if __name__ == '__main__':
    main()