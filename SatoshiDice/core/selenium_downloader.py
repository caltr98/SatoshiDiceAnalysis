import time
import os
from selenium import webdriver
from selenium.webdriver.firefox.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException
from webdriver_manager.firefox import GeckoDriverManager

def download_wallet_data(addresses, destination_path):

    # Downloads all addresses given a dict

    # Creates path if it doesn't exist
    if not os.path.exists(destination_path):
        os.makedirs(destination_path)
        print(f'Created folder: {destination_path}')

    # Sets Firefox as Webdriver in headless mode
    options = webdriver.FirefoxOptions()
    options.add_argument('--headless')
    # Sets width and height in order to prevent element not found
    options.add_argument('--width=1920')
    options.add_argument('--height=1080')

    # Sets destination_path as download folder
    options.set_preference('browser.download.folderList', 2)
    options.set_preference('browser.download.dir', destination_path)
    options.set_preference('browser.download.useDownloadDir', True)

    # Creates driver with options
    driver = webdriver.Firefox(service=Service(GeckoDriverManager().install()), options=options)
    wait = WebDriverWait(driver, 5)

    try:
        for address in addresses:
            url = f'https://www.walletexplorer.com/address/{address}'
            print(f"Processing: {address}")

            try:
                driver.get(url)

                # Waits for element to be clickable and finds it using x-path
                # searches for input as a tag and value = download
                download_button = wait.until(EC.element_to_be_clickable((By.XPATH, "//input[@value='Download']")))
                download_button.click()

                try:
                    # Clicks ok for 'You are downloading a large file, are you sure'

                    WebDriverWait(driver, 2).until(EC.alert_is_present())
                    driver.switch_to.alert.accept()
                    print(f'Accepted popup for {address}')
                except TimeoutException:
                    pass

                # waits before going to the next page
                time.sleep(2)

            except Exception as e:
                print(f'Failed to process {address}: {e}')

    finally:
        print('Download process has finished.')
        driver.quit()