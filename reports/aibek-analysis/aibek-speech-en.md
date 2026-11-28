# Aibek's part — English speech (2–3 minutes)

Good morning. My name is Aibek. My part is data collection, data quality, salary visibility, publication dates, and the baseline for the regression.

First, collection. Our main source was rabota.kz. We used its public sitemap to find 7,459 possible job pages and saved 1,100 real advertisements. After cleaning, we have 1,076 rows. We also checked two pilots: 50 ads from hh.kz RSS and 50 from rabota.kz. We used only public pages, waited at least one second between requests, and did not enter résumés or private profiles. We did not scrape Enbek.kz because its rules do not allow automatic access.

Second, results. 959 of 1,076 ads, or 89.1 percent, show a salary. 117, or 10.9 percent, do not. But only 918 salaries are in tenge. The other 41 are in dollars, euros or rubles, so we did not convert them, and our salary analysis uses only the 918 KZT ads.

The date analysis shows that 93.3 percent of ads were published in 2026. The highest months are June with 132 ads and August with 130. But this is not a market trend. It describes what the archive contains. Older and expired ads are not equally represented, and November is incomplete because we collected the data on 20 November.

Third, quality and model. The cleaned file has 1,076 unique source-and-ID pairs, zero duplicates, zero missing dates, and zero missing descriptions. The main limitation is pay period. The source does not give a clear monthly period for every ad, and 873 ads have no period words. Some amounts are below 10,000 tenge, so they are probably hourly or daily pay. Our model therefore predicts advertised amounts, not monthly salaries. We must say this clearly.

For the model, I built a median baseline. It predicts 300,000 tenge from the training data. On 184 test ads, its mean absolute error is 187,512 tenge. I checked leakage: train and test IDs do not overlap, and the baseline uses only the training target. Zhanassyl's regression was not available, so I could not say if it beats the baseline. The comparison script is ready and will use exactly the same test rows.

To conclude, we have a large sample for descriptive analysis, but it is a convenience sample of public ads. The next step is to compare the regression with the baseline and fix the pay-period problem before interpreting the model as a monthly salary model. Thank you.
