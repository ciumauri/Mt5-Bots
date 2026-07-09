"""Universo de ETFs — espelho do notebook 2 (DHI0016)."""

EQUITY_ETFS: dict[str, str] = {
    "QQQ": "Invesco QQQ Trust",
    "VTI": "Vanguard Total Stock Market ETF",
    "VYM": "Vanguard High Dividend Yield ETF",
    "IWM": "iShares Russell 2000 ETF",
    "SMDV": "ProShares Russell 2000 Dividend Growers",
    "SPYG": "SPDR Portfolio S&P 500 Growth ETF",
    "IWF": "iShares Russell 1000 Growth ETF",
    "VO": "Vanguard Mid-Cap ETF",
    "VBR": "Vanguard Small-Cap Value ETF",
    "VOE": "Vanguard Mid-Cap Value ETF",
    "SPGP": "Invesco S&P 500 GARP ETF",
    "REGL": "S&P MidCap 400 Dividend Aristocrats ETF",
    "IWV": "iShares Russell 3000 ETF",
    "XLF": "Financial Select Sector SPDR Fund",
    "XLE": "Energy Select Sector SPDR Fund",
    "XLK": "Technology Select Sector SPDR Fund",
    "XLV": "Health Care Select Sector SPDR Fund",
    "XLY": "Consumer Discretionary Select Sector SPDR Fund",
    "XLI": "Industrial Select Sector SPDR Fund",
    "XLP": "Consumer Staples Select Sector SPDR Fund",
    "XLU": "Utilities Select Sector SPDR Fund",
    "XLC": "Communication Services Select Sector SPDR Fund",
    "SOXX": "iShares Semiconductor ETF",
    "MOAT": "VanEck Morningstar Wide Moat ETF",
    "ARKK": "ARK Innovation ETF",
    "ARKG": "ARK Genomic Revolution ETF",
    "ARKW": "ARK Next Generation Internet ETF",
    "SDY": "SPDR S&P Dividend ETF",
    "USMV": "iShares Edge MSCI Min Vol USA ETF",
    "HDV": "iShares Core High Dividend ETF",
    "DIA": "SPDR Dow Jones Industrial Average ETF Trust",
    "FDN": "First Trust Dow Jones Internet Index Fund",
    "VIG": "Vanguard Dividend Appreciation ETF",
    "FPX": "First Trust US Equity Opportunities ETF",
    "ITB": "iShares U.S. Home Construction ETF",
    "ITA": "iShares U.S. Aerospace & Defense ETF",
    "DES": "WisdomTree U.S. SmallCap Dividend Fund",
    "XMLV": "Invesco S&P MidCap Low Volatility ETF",
    "SPY": "SPDR S&P 500 ETF Trust",
    "QTUM": "Defiance Quantum ETF",
}

FIXED_INCOME_ETFS: dict[str, str] = {
    "TLT": "iShares 20+ Year Treasury Bond ETF",
    "IEF": "iShares 7-10 Year Treasury Bond ETF",
    "SHY": "iShares 1-3 Year Treasury Bond ETF",
    "BIL": "SPDR Bloomberg 1-3 Month T-Bill ETF",
    "AGG": "iShares Core U.S. Aggregate Bond ETF",
    "LQD": "iShares iBoxx $ Investment Grade Corporate Bond ETF",
    "HYG": "iShares iBoxx $ High Yield Corporate Bond ETF",
    "MBB": "iShares MBS ETF",
    "PFF": "iShares Preferred and Income Securities ETF",
}

OTHER_ETFS: dict[str, str] = {
    "GLD": "SPDR Gold Shares",
    "SLV": "iShares Silver Trust",
    "DBC": "Invesco DB Commodity Index Tracking Fund",
    "USO": "United States Oil Fund",
    "PICK": "iShares MSCI Global Metals & Mining Producers ETF",
    "UUP": "Invesco DB US Dollar Index Bullish Fund",
    "GDX": "VanEck Vectors Gold Miners ETF",
    "GDXJ": "VanEck Vectors Junior Gold Miners ETF",
    "DBA": "Invesco DB Agriculture Fund",
}


def all_tickers() -> list[str]:
    return (
        list(EQUITY_ETFS.keys())
        + list(FIXED_INCOME_ETFS.keys())
        + list(OTHER_ETFS.keys())
    )
