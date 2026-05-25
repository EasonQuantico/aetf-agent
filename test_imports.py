import sys
import os

# Add project root to path
sys.path.insert(0, r'k:\desktop\ETF-stock\aetf-agent')

modules = [
    ('app.frontend.dashboard', 'Dashboard'),
    ('app.frontend.inline_export', 'Inline Export'),
    ('app.frontend.hot_stocks', 'Hot Stocks'),
    ('app.frontend.score_table', 'Score Table'),
    ('app.frontend.backtest', 'Backtest'),
    ('core.export.history_manager', 'History Manager'),
    ('core.export.report_generator', 'Report Generator'),
    ('core.data.astock.provider', 'AStock Provider'),
]

print("Testing module imports...")
errors = []
for module_path, name in modules:
    try:
        __import__(module_path)
        print("[OK] " + name + " (" + module_path + ")")
    except Exception as e:
        print("[FAIL] " + name + " (" + module_path + "): " + str(e))
        errors.append((name, e))
        
print("")
if errors:
    print(str(len(errors)) + " module(s) failed:")
    for name, e in errors:
        print("  - " + name + ": " + str(e))
else:
    print("All modules imported successfully!")
print("Import test completed.")