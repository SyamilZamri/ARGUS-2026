from argus_core.engine.scanner import ArgusScanner

scanner = ArgusScanner(source='demo')
for row in scanner.scan_us(limit=10):
    print(row.snapshot.symbol, row.score, row.decision, row.risk_level, row.reasons[:2])
