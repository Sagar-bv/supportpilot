
from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import Tenant, Customer


def seed():
    with SessionLocal() as db:
        tenant = db.scalar(
            select(Tenant).where(Tenant.slug == "supportpilot-dev")
        )

        if tenant is None:
            tenant = Tenant(
                name="SupportPilot Development",
                slug="supportpilot-dev",
                is_active=True,
            )
            db.add(tenant)
            db.flush()
            print("Created development tenant.")
        else:
            print("Development tenant already exists.")

        customer = db.scalar(
            select(Customer).where(
                Customer.tenant_id == tenant.id,
                Customer.email == "customer@example.com",
            )
        )

        if customer is None:
            customer = Customer(
                tenant_id=tenant.id,
                name="Demo Customer",
                email="customer@example.com",
            )
            db.add(customer)
            db.flush()
            print("Created demo customer.")
        else:
            print("Demo customer already exists.")

        db.commit()

        print(f"Tenant ID: {tenant.id}")
        print(f"Customer ID: {customer.id}")
        print(f"Customer tenant ID: {customer.tenant_id}")


if __name__ == "__main__":
    seed()
