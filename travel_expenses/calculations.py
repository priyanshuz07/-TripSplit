"""Pure money logic. All amounts are Decimal rupees; splitting is done in whole paise."""
from dataclasses import dataclass
from decimal import Decimal

PAISA = Decimal("0.01")
ZERO = Decimal("0.00")


def split_equally(total, count):
    """Split total into `count` shares that add up to it exactly.

    Leftover paise go one each to the first members, so shares differ by at most 0.01.
    """
    if count <= 0:
        return []
    paise = int(total.quantize(PAISA) / PAISA)
    base, extra = divmod(paise, count)
    return [(base + (1 if i < extra else 0)) * PAISA for i in range(count)]


@dataclass
class Balance:
    member: object
    paid: Decimal
    share: Decimal

    @property
    def net(self):
        """Positive: should receive. Negative: should pay."""
        return self.paid - self.share

    @property
    def amount_due(self):
        return abs(self.net)


@dataclass
class Transfer:
    payer: object
    receiver: object
    amount: Decimal


def settle(balances):
    """Greedy settlement: largest debtor pays largest creditor. At most n-1 transfers."""
    debtors = [[-b.net, i, b.member] for i, b in enumerate(balances) if b.net < 0]
    creditors = [[b.net, i, b.member] for i, b in enumerate(balances) if b.net > 0]
    transfers = []
    while debtors and creditors:
        debtor = max(debtors, key=lambda row: (row[0], -row[1]))
        creditor = max(creditors, key=lambda row: (row[0], -row[1]))
        amount = min(debtor[0], creditor[0])
        transfers.append(Transfer(debtor[2], creditor[2], amount))
        debtor[0] -= amount
        creditor[0] -= amount
        debtors = [row for row in debtors if row[0]]
        creditors = [row for row in creditors if row[0]]
    return transfers


def summarise(members, expenses):
    """The trip total is split once (not per expense), so rounding never accumulates."""
    members, expenses = list(members), list(expenses)
    total = sum((e.amount for e in expenses), ZERO)
    paid = {m.pk: ZERO for m in members}
    for expense in expenses:
        paid[expense.paid_by_id] += expense.amount
    shares = split_equally(total, len(members))
    balances = [Balance(m, paid[m.pk], share) for m, share in zip(members, shares)]
    return {"total": total, "balances": balances, "transfers": settle(balances)}
