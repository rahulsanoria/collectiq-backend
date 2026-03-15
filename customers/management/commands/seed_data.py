"""
Management command to seed CollectIQ with realistic mock data
Run: python manage.py seed_data
"""

import random
from datetime import date, timedelta
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from customers.models import Customer
from loans.models import Loan, Payment
from collections_engine.models import CollectionCase, CallLog, CommunicationLog
from faker import Faker

fake = Faker('en_IN')  # Indian locale for realistic data


class Command(BaseCommand):
    help = 'Seed database with realistic collections mock data'

    def handle(self, *args, **kwargs):
        self.stdout.write('🌱 Seeding CollectIQ database...')

        # Clear existing data
        CallLog.objects.all().delete()
        CommunicationLog.objects.all().delete()
        CollectionCase.objects.all().delete()
        Payment.objects.all().delete()
        Loan.objects.all().delete()
        Customer.objects.all().delete()
        User.objects.filter(is_superuser=False).delete()

        # Create agents
        agents = self._create_agents()
        self.stdout.write(f'  ✅ Created {len(agents)} agents')

        # Create customers
        customers = self._create_customers(50)
        self.stdout.write(f'  ✅ Created {len(customers)} customers')

        # Create loans
        loans = self._create_loans(customers)
        self.stdout.write(f'  ✅ Created {len(loans)} loans')

        # Create payments
        self._create_payments(loans)
        self.stdout.write(f'  ✅ Created payment history')

        # Create collection cases (overdue loans)
        cases = self._create_cases(loans)
        self.stdout.write(f'  ✅ Created {len(cases)} collection cases')

        # Create call logs
        self._create_call_logs(cases, agents)
        self.stdout.write(f'  ✅ Created call logs')

        # Create communication logs
        self._create_communication_logs(cases)
        self.stdout.write(f'  ✅ Created communication logs')

        self.stdout.write(self.style.SUCCESS('\n🎉 Database seeded successfully!'))
        self.stdout.write(f'  Customers:   {Customer.objects.count()}')
        self.stdout.write(f'  Loans:       {Loan.objects.count()}')
        self.stdout.write(f'  Payments:    {Payment.objects.count()}')
        self.stdout.write(f'  Cases:       {CollectionCase.objects.count()}')
        self.stdout.write(f'  Call Logs:   {CallLog.objects.count()}')
        self.stdout.write(f'  Messages:    {CommunicationLog.objects.count()}')

    def _create_agents(self):
        agents = []
        agent_names = [
            ('Priya', 'Sharma'), ('Rahul', 'Verma'), ('Anjali', 'Singh'),
            ('Kiran', 'Kumar'), ('Deepak', 'Nair')
        ]
        for first, last in agent_names:
            user = User.objects.create_user(
                username=f'{first.lower()}.{last.lower()}',
                first_name=first,
                last_name=last,
                email=f'{first.lower()}@collectiq.com',
                password='password123'
            )
            agents.append(user)
        return agents

    def _create_customers(self, count):
        customers = []
        languages = ['hindi', 'english', 'telugu', 'tamil', 'marathi', 'kannada']
        risk_levels = ['low', 'low', 'low', 'medium', 'medium', 'high']
        cities = [
            ('Mumbai', 'Maharashtra'), ('Delhi', 'Delhi'),
            ('Bangalore', 'Karnataka'), ('Hyderabad', 'Telangana'),
            ('Chennai', 'Tamil Nadu'), ('Pune', 'Maharashtra'),
            ('Ahmedabad', 'Gujarat'), ('Kolkata', 'West Bengal'),
        ]

        indian_names = [
            'Amit Kumar', 'Priya Sharma', 'Rajesh Verma', 'Sunita Devi',
            'Vikram Singh', 'Pooja Patel', 'Suresh Nair', 'Anita Reddy',
            'Manoj Gupta', 'Kavita Joshi', 'Ravi Shankar', 'Meena Pillai',
            'Deepak Yadav', 'Rekha Mishra', 'Arun Tiwari', 'Shalini Dubey',
            'Vinod Chaudhary', 'Geeta Pandey', 'Santosh Rao', 'Usha Mehta',
            'Prakash Iyer', 'Lakshmi Krishnan', 'Sunil Bhat', 'Radha Kulkarni',
            'Ganesh Pawar', 'Savita Desai', 'Ramesh Patil', 'Shobha Nayak',
            'Ashok Hegde', 'Pushpa Shetty', 'Mohan Das', 'Leela Menon',
            'Harish Gowda', 'Nalini Rao', 'Balaji Naidu', 'Vasantha Devi',
            'Kishore Reddy', 'Padma Latha', 'Venkat Raman', 'Saroja Devi',
            'Murali Krishna', 'Bhavani Shankar', 'Gopal Swamy', 'Uma Mahesh',
            'Sridhar Babu', 'Manjula Devi', 'Nagaraj Urs', 'Kamala Bai',
            'Shivakumar GS', 'Thimmaiah Naik'
        ]

        for i in range(count):
            city, state = random.choice(cities)
            risk = random.choice(risk_levels)
            propensity = round(random.uniform(0.3, 0.9) if risk == 'low'
                               else random.uniform(0.2, 0.6) if risk == 'medium'
                               else random.uniform(0.1, 0.4), 2)

            customer = Customer.objects.create(
                name=indian_names[i % len(indian_names)],
                phone=f'+91{random.randint(7000000000, 9999999999)}',
                email=f'customer{i+1}@example.com',
                city=city,
                state=state,
                monthly_income=round(random.uniform(20000, 80000), 2),
                credit_score=random.randint(580, 780),
                employment_type=random.choice(['salaried', 'self_employed', 'business']),
                preferred_language=random.choice(languages),
                preferred_contact=random.choice(['call', 'whatsapp', 'email']),
                risk_level=risk,
                propensity_score=propensity,
                best_call_window=random.choice(['morning', 'afternoon', 'evening']),
                sentiment_score=round(random.uniform(0.3, 0.9), 2),
            )
            customers.append(customer)
        return customers

    def _create_loans(self, customers):
        loans = []
        vehicle_types = ['motorcycle', 'scooter', 'electric', 'moped']
        loan_counter = 1000

        for customer in customers:
            # 70% customers have 1 loan, 30% have 2
            num_loans = 2 if random.random() < 0.3 else 1

            for _ in range(num_loans):
                principal = round(random.uniform(50000, 200000), 2)
                rate = round(random.uniform(12, 18), 2)
                tenure = random.choice([24, 36, 48, 60])
                monthly_rate = rate / 12 / 100
                emi = round(principal * monthly_rate * (1 + monthly_rate)**tenure /
                            ((1 + monthly_rate)**tenure - 1), 2)

                disbursement = date.today() - timedelta(days=random.randint(180, 720))
                emis_paid = (date.today() - disbursement).days // 30
                emis_paid = min(emis_paid, tenure)
                emis_remaining = tenure - emis_paid
                missed = random.randint(1, 3) if customer.risk_level in ['medium', 'high'] else 0
                outstanding = round(emi * emis_remaining, 2)

                # Some loans are overdue (these become collection cases)
                days_overdue = 0
                status = 'active'
                if customer.risk_level in ['medium', 'high'] or random.random() < 0.3:
                    days_overdue = random.randint(1, 30)
                    status = 'overdue'

                next_emi = date.today() - timedelta(days=days_overdue) if days_overdue else date.today() + timedelta(days=random.randint(1, 30))

                loan = Loan.objects.create(
                    customer=customer,
                    loan_number=f'OTO{loan_counter:06d}',
                    vehicle_type=random.choice(vehicle_types),
                    principal=principal,
                    interest_rate=rate,
                    tenure_months=tenure,
                    emi_amount=emi,
                    outstanding=outstanding,
                    status=status,
                    disbursement_date=disbursement,
                    next_emi_date=next_emi,
                    days_overdue=days_overdue,
                    emis_paid=emis_paid,
                    emis_remaining=emis_remaining,
                    missed_emis=missed,
                )
                loans.append(loan)
                loan_counter += 1

        return loans

    def _create_payments(self, loans):
        for loan in loans:
            for i in range(loan.emis_paid):
                due_date = loan.disbursement_date + timedelta(days=30 * (i + 1))
                # Occasionally miss payments for risky customers
                missed = (random.random() < 0.15 and
                          loan.customer.risk_level in ['medium', 'high'])
                status = 'missed' if missed else 'paid'
                paid_date = due_date + timedelta(days=random.randint(0, 5)) if not missed else None
                Payment.objects.create(
                    loan=loan,
                    due_date=due_date,
                    paid_date=paid_date,
                    due_amount=loan.emi_amount,
                    paid_amount=loan.emi_amount if not missed else 0,
                    status=status,
                    late_fee=0 if not missed else round(loan.emi_amount * 0.02, 2),
                )

    def _create_cases(self, loans):
        cases = []
        case_counter = 1
        overdue_loans = [l for l in loans if l.status == 'overdue']

        for loan in overdue_loans:
            priority = round(
                (loan.days_overdue / 30) * 0.4 +
                (1 - loan.customer.propensity_score) * 0.4 +
                (loan.customer.credit_score < 650) * 0.2, 2
            )
            strategies = [
                'Start with empathetic tone. Customer has good history. Offer flexible payment dates.',
                'Customer showing payment stress. Discuss hardship program options.',
                'High value customer. Offer rate reduction to retain relationship.',
                'Multiple missed EMIs. Escalate if no PTP in this call.',
                'First time overdue. Gentle reminder approach. No pressure.',
            ]
            case = CollectionCase.objects.create(
                customer=loan.customer,
                loan=loan,
                case_number=f'CASE{case_counter:06d}',
                bucket='early',
                days_overdue=loan.days_overdue,
                overdue_amount=loan.emi_amount * loan.missed_emis or loan.emi_amount,
                status='open',
                ai_priority_score=min(priority, 1.0),
                ai_strategy=random.choice(strategies),
                ai_best_time=loan.customer.best_call_window,
            )
            cases.append(case)
            case_counter += 1

        return cases

    def _create_call_logs(self, cases, agents):
        outcomes = ['ptp', 'partial', 'hardship', 'dispute', 'no_contact']
        sentiments = ['positive', 'neutral', 'negative']
        summaries = [
            'Customer acknowledged overdue EMI. Promised to pay by end of week. Mentioned salary delay as reason.',
            'Customer was cooperative. Agreed to partial payment of 50% today. Balance within 15 days.',
            'Customer reported job loss. Enrolled in hardship program. 3-month moratorium granted.',
            'Customer disputed the overdue amount. Claims payment was made. Ticket raised for investigation.',
            'No answer on primary number. Tried 3 times. Will retry tomorrow morning.',
            'Customer was initially resistant but agreed to PTP after explaining late fee implications.',
            'Customer requested callback. Will be available after 6 PM on weekdays.',
        ]

        for case in cases:
            # 1-3 calls per case
            num_calls = random.randint(1, 3)
            for i in range(num_calls):
                outcome = random.choice(outcomes)
                ptp_date = date.today() + timedelta(days=random.randint(3, 10)) if outcome == 'ptp' else None
                ptp_amount = case.loan.emi_amount if outcome == 'ptp' else None

                CallLog.objects.create(
                    case=case,
                    agent=random.choice(agents),
                    called_at=fake.date_time_between(start_date='-7d', end_date='now'),
                    duration_secs=random.randint(60, 600),
                    outcome=outcome,
                    ptp_date=ptp_date,
                    ptp_amount=ptp_amount,
                    recording_url=f's3://collectiq-recordings/call_{case.case_number}_{i}.mp3',
                    transcript='',
                    ai_summary=random.choice(summaries),
                    ai_outcome=outcome,
                    ai_sentiment=random.choice(sentiments),
                    ai_sentiment_score=round(random.uniform(0.3, 0.9), 2),
                    ai_compliance_flag=random.random() < 0.05,
                )

    def _create_communication_logs(self, cases):
        whatsapp_messages = [
            'Namaste {name}ji, aapki OTO Capital EMI {amount} rupaye due hai. Kripya jaldi payment karein.',
            'Dear {name}, your EMI of Rs.{amount} is overdue. Please pay at your earliest convenience.',
            '{name}ji, aapka loan account review mein hai. Hamare agent se baat karein: 1800-XXX-XXXX',
            'Hi {name}, we noticed your EMI payment is pending. Click here to pay: pay.otocapital.in',
        ]

        for case in cases:
            # 1-2 messages per case
            for _ in range(random.randint(1, 2)):
                msg_template = random.choice(whatsapp_messages)
                message = msg_template.format(
                    name=case.customer.name.split()[0],
                    amount=int(case.loan.emi_amount)
                )
                CommunicationLog.objects.create(
                    case=case,
                    channel=random.choice(['whatsapp', 'sms', 'email']),
                    message=message,
                    language=case.customer.preferred_language,
                    status=random.choice(['delivered', 'read', 'responded']),
                    ai_generated=True,
                    variant=random.choice(['A', 'B']),
                )

