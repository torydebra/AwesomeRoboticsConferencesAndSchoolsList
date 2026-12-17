import requests
from datetime import datetime, timezone
from bs4 import BeautifulSoup
import json
import glob
from playwright.sync_api import sync_playwright

class Conference:
    def __init__(self, shortName, name, start, end, deadline, city, country, link, type, addressLink, note, year):

        self.shortName = shortName
        self.name = name
        self.start = start
        self.end = end
        self.deadline = deadline
        self.city = city
        self.country = country
        self.link = link
        self.type = type
        self.addressLink = addressLink
        self.note = note
        self.year = year

    def as_dict(self):
        return {'shortName': self.shortName, 'name': self.name, 'start': self.start, 'end': self.end, 'deadline': self.deadline, 'city': self.city, 'country': self.country, 'link': self.link, 'type': self.type, 'addressLink': self.addressLink, 'note': self.note}


def create_conference(row):
    print("creating conference")
    is_conf = row.find(attrs={'class':'tec-events-calendar-list__category tribe-events-calendar__category--conferences'})
    if is_conf is None:
        return None

    conf_title = row.find(attrs={'class':'tribe-events-calendar-list__event-title-link'})
    conf_title_text = ""

    link = ""

    if (conf_title.name == 'a') :
        link = conf_title['href'].strip()
        conf_title_text = conf_title.text.strip()
    else :
        conf_title_text = ''.join(conf_title.find_all(string=True, recursive=False)).strip()

    #print(conf_title_text)
    #print(link)

    words = conf_title_text.split()
    year = words[0]
    shortName = words[-1]
    name = ' '.join(words[1:-1])
    #print(year)
    #print(shortName)
    #print(name)

    conf_place = row.find(attrs={'class':'tribe-events-calendar-list__event-venue-address'}).text
    conf_place_split = conf_place.split(',')
    if (len(conf_place_split) > 0):
        country = conf_place_split[-1].strip()
    else:
        country = ""
    if (len(conf_place_split) > 1):
        city = conf_place_split[-2].strip()
    else:
        city = ""

    # print(country)
    # print(city)


    conf_date_start = row.find("time").get("datetime")
    start_datetime = datetime.strptime(conf_date_start, "%Y-%m-%d")
    start = start_datetime.strftime("%Y-%m-%d")

    # END DATE
    conf_date_end = row.find(class_="tribe-event-date-end").text
    conf_date_end_split = conf_date_end.split("@")[0].strip()

    # Handle end dates with or without an explicit year
    try:
        end_datetime = datetime.strptime(conf_date_end_split, "%B %d, %Y")
    except ValueError:
        end_datetime = datetime.strptime(
            f"{conf_date_end_split} {start_datetime.year}",
            "%B %d %Y"
        )

        # Handle conferences spanning two calendar years
        if end_datetime < start_datetime:
            end_datetime = end_datetime.replace(year=start_datetime.year + 1)

    end = end_datetime.strftime("%Y-%m-%d")

    # print(start)
    # print(end)

    #deadline
    deadline = ""
    # abstract_date_element = row.find('div', class_='conf-sub-date')
    # if abstract_date_element:
    #   title_attribute = abstract_date_element.find('span', {'title': True})
    #   timestamp = title_attribute['title'].replace('abs', '')
    #   deadline = datetime.fromtimestamp(int(timestamp), timezone.utc).strftime('%Y-%m-%d')

    print(name)
    print(year)
    print(shortName[1:-1])
    print(city)
    print(country)
    print(start)
    print(end)
    print(" ")

    return Conference(shortName[1:-1], name, start, end, deadline, city, country, link, "Conference", "", "", year)


def main():
    # Send a GET request to the webpage
    url = "https://www.ieee-ras.org/events/category/conferences/"
    soup = None

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)  # set False to see browser
        context = browser.new_context()
        page = context.new_page()

        page.goto(url, wait_until="networkidle")

        # Wait a bit for Cloudflare challenge to complete
        page.wait_for_timeout(1000)

        html = page.content()

        soup = BeautifulSoup(html, "html.parser")

        browser.close()

    #print(soup)
    confs = soup.find_all(attrs={'class':'tribe-events-calendar-list__event-header'})
    #print(confs)


    json_confs_dict = {}
    json_file_to_update = {}

    # Parse all www/data/conf***.json files
    json_files = glob.glob("../www/data/conf*.json")
    #print(json_files)
    existent_confs_dict = {}
    for file in json_files:
        with open(file, 'r') as f:
            
            year = file.split("conf")[1].split(".json")[0]

            json_confs = json.load(f)
            json_confs_dict[year] = json_confs
            json_file_to_update[year] =  False

            #print(json_confs)
            for json_conf in json_confs:
                #print(json_conf)
                #print(json_conf['shortName'])
                if year in existent_confs_dict:
                    existent_confs_dict[year][json_conf['shortName'].upper()] = json_conf
                else:
                    existent_confs_dict[year] = {json_conf['shortName'].upper(): json_conf}

    offset_insertion = 0 
    for row in confs:
        scraped_conf = create_conference(row)
        if scraped_conf is None:
            continue

        if not (scraped_conf.shortName.upper() in existent_confs_dict[scraped_conf.year]):
            #ignore roman already present because of bad format
            # if (scraped_conf.name == "34th IEEE International Conference on Robot and Human Interactive Communication (RO-MAN)"):
            #     continue

            #print(vars(scraped_conf))
            print("Adding ", scraped_conf.shortName, scraped_conf.year)
            json_file_to_update[scraped_conf.year] = True

            index_to_insert = 0
            #to keep track of the inserted one, since we can not updated existent_confs_dict inserting in "the middle"
            #so this is the offset to add to the index_to_insert
            for shortName, conf in existent_confs_dict[scraped_conf.year].items():
                try:
                    conf_date_start = datetime.strptime(conf['start'], '%Y-%m-%d')
                except:
                    #date invalid (e.g. just year) ignore this entity and put the current one before
                    break
                try:
                    scraped_conf_date_start = datetime.strptime(scraped_conf.start, '%Y-%m-%d')
                except:
                    #date invalid (e.g. just year) put as last
                    index_to_insert = len(existent_confs_dict[scraped_conf.year])
                    break

                #print(conf_date_start)
                #print(scraped_conf_date_start)

                if (conf_date_start < scraped_conf_date_start):
                    index_to_insert += 1

                elif (conf_date_start == scraped_conf_date_start):
                    conf_date_end = datetime.strptime(conf['end'], '%Y-%m-%d')
                    scraped_conf_date_end = datetime.strptime(scraped_conf.end, '%Y-%m-%d')

                    if (conf_date_end < scraped_conf_date_end):
                        #must be put after, otherwise it will be put before
                        index_to_insert += 1
                
                    # do not consider the case when two conf has the same init date, and different end date... not so important having so detailed order
                    break

                else:   
                    break

            json_confs_dict[scraped_conf.year].insert(index_to_insert+offset_insertion, scraped_conf.as_dict())
            offset_insertion += 1

    updated = False
    #dump on file
    for year, json_confs in json_confs_dict.items():
        json_file_path = "../www/data/conf" + year + ".json"

        if json_file_to_update[year]:
            with open(json_file_path, 'w') as file:
                json.dump(json_confs, file, indent=2)  
                file.close()
                print("Updated file: ", json_file_path)
                updated = True
        else:
            print("No update for file: ", json_file_path)
    
    return updated

if __name__ == "__main__":
    import sys
    result = main()
    sys.exit(0 if result else 1)




