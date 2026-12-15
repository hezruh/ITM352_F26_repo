# Requirements document indicating how the requirements were satisfied (this often involves referring to the testing plan)
Your program must: 
1. Originality and Creativity.
   - The checkpoint document records a web search which found no exisiting app that combines virtual retail therapy and shoe shopping. Sole Therapy closes that gap by combining the two. Additionally, our program implements functional features like real-life price tracking for shoes and the social aspect to share closets with friends. Our stretch goals are also unique, adding personality types based on spending habits and virtual raffles for users to take part in. 

2. Demonstrate application of all technical issues form the course:
   - The app takes input from HTML forms (search, size, cart, etc.) and CSV files. It outputs web pages that show wallet balances, statistics, and other features present in our app. The code is also split through various functions across different modules, while also utilizing ~20 flask routes. Our code utilizes lists, dictionaries, pandas DF, along with other components that we learned throughout the semester. Throughout the code incorporates different error handling methods (Value, HTTP, URL) as well to account for a user's invalid inputs.
   - We've also used pandas and pivot tables in data_analysis.py, using dataframes to analyze user activity through our app. price_alerts.py also utilizes web scraping, parsing retailer product pages to read the prices for our catalog. For the user interface, we used flask with Jinja templates, sessions, and static CSS.
 
3. MIS Project Management Practices:  
   - The files in this folder serve as documentation of our work. Assignment4Checkpoint.md documents our project proposal along with the plan of execution. The README explains how to install, run and test the app. MARKET_FEED.md explains the optional data feed and email setup.
   - AI was used to create the testing files for our programs. They cover the storefront (cart, checkout, returns, sharing, trending), price alerts, the market feed, the archetype rules and the new pandas and chart functions, including error cases like empty or broken CSV files.
   
4.  Produce a Polished Final Product:  
   - The app is organized into separate modules for routes, data analysis, charts, price alerts, the market feed and stretch features, with templates and styles in their own folders. All tests pass, with every page loading without errors. The store is designed to be friendly to use: it has clear navigation, flash messages that explain what happened, "nothing here yet" messages when there's no data, and pretend money throughout so shoppers can't make a costly mistake.
 
