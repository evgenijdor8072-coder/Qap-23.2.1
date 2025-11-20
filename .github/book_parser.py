import requests
from bs4 import BeautifulSoup
import json
import csv
import time
from typing import List, Dict, Optional
from urllib.parse import urljoin
import logging

# Настройка логирования
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class BookParser:
    """
    Парсер книг с сайта books.toscrape.com для анализа книжного рынка
    и построения рекомендательной системы
    """
    
    def __init__(self, base_url: str = "https://books.toscrape.com"):
        self.base_url = base_url
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        })
    
    def get_all_categories(self) -> List[Dict[str, str]]:
        """
        Получение списка всех категорий книг
        
        Returns:
            Список словарей с информацией о категориях
        """
        try:
            response = self.session.get(self.base_url)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            categories = []
            
            # Поиск категорий в боковой панели
            category_section = soup.find('div', class_='side_categories')
            if category_section:
                category_links = category_section.find_all('a')
                for link in category_links[1:]:  # Пропускаем первую ссылку "Books"
                    category_name = link.get_text(strip=True)
                    category_url = urljoin(self.base_url, link['href'])
                    categories.append({
                        'name': category_name,
                        'url': category_url
                    })
            
            logger.info(f"Найдено категорий: {len(categories)}")
            return categories
            
        except requests.RequestException as e:
            logger.error(f"Ошибка при получении категорий: {e}")
            return []
    
    def get_books_from_category(self, category_url: str, max_books: int = 50) -> List[Dict]:
        """
        Получение книг из определенной категории
        
        Args:
            category_url: URL категории
            max_books: Максимальное количество книг для сбора
        
        Returns:
            Список словарей с информацией о книгах
        """
        books = []
        current_url = category_url
        
        try:
            while current_url and len(books) < max_books:
                response = self.session.get(current_url)
                response.raise_for_status()
                
                soup = BeautifulSoup(response.content, 'html.parser')
                
                # Парсинг книг на текущей странице
                page_books = self._parse_books_page(soup)
                books.extend(page_books)
                
                # Проверка наличия следующей страницы
                next_button = soup.find('li', class_='next')
                if next_button:
                    next_link = next_button.find('a')
                    if next_link:
                        current_url = urljoin(current_url, next_link['href'])
                    else:
                        current_url = None
                else:
                    current_url = None
                
                # Задержка для избежания блокировки
                time.sleep(1)
                
                logger.info(f"Собрано книг: {len(books)}")
                
        except requests.RequestException as e:
            logger.error(f"Ошибка при получении книг из категории: {e}")
        
        return books[:max_books]
    
    def _parse_books_page(self, soup: BeautifulSoup) -> List[Dict]:
        """Парсинг страницы с книгами"""
        books = []
        
        book_elements = soup.find_all('article', class_='product_pod')
        for book_element in book_elements:
            book_info = self._parse_book_element(book_element)
            if book_info:
                books.append(book_info)
        
        return books
    
    def _parse_book_element(self, book_element) -> Optional[Dict]:
        """Парсинг элемента книги"""
        try:
            # Название книги
            title_element = book_element.find('h3').find('a')
            title = title_element.get('title', '').strip()
            
            # URL книги
            book_url = urljoin(self.base_url, title_element.get('href', ''))
            
            # Цена
            price_element = book_element.find('p', class_='price_color')
            price = price_element.get_text(strip=True) if price_element else "N/A"
            
            # Наличие
            availability_element = book_element.find('p', class_='instock')
            availability = availability_element.get_text(strip=True) if availability_element else "N/A"
            
            # Рейтинг
            rating_element = book_element.find('p', class_='star-rating')
            rating = self._parse_rating(rating_element) if rating_element else "N/A"
            
            return {
                'title': title,
                'url': book_url,
                'price': price,
                'availability': availability,
                'rating': rating,
                'scraped_at': time.strftime('%Y-%m-%d %H:%M:%S')
            }
            
        except Exception as e:
            logger.error(f"Ошибка при парсинге элемента книги: {e}")
            return None
    
    def _parse_rating(self, rating_element) -> str:
        """Парсинг рейтинга книги"""
        rating_classes = rating_element.get('class', [])
        for cls in rating_classes:
            if cls.startswith('One'):
                return '1/5'
            elif cls.startswith('Two'):
                return '2/5'
            elif cls.startswith('Three'):
                return '3/5'
            elif cls.startswith('Four'):
                return '4/5'
            elif cls.startswith('Five'):
                return '5/5'
        return 'N/A'
    
    def get_detailed_book_info(self, book_url: str) -> Dict:
        """
        Получение детальной информации о книге
        
        Args:
            book_url: URL страницы книги
        
        Returns:
            Словарь с детальной информацией о книге
        """
        try:
            response = self.session.get(book_url)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Основная информация
            title = soup.find('h1').get_text(strip=True) if soup.find('h1') else "N/A"
            
            # Цена
            price_element = soup.find('p', class_='price_color')
            price = price_element.get_text(strip=True) if price_element else "N/A"
            
            # Описание
            description_element = soup.find('meta', attrs={'name': 'description'})
            description = description_element.get('content', '').strip() if description_element else "N/A"
            
            # Информация о продукте
            product_info = {}
            info_table = soup.find('table', class_='table table-striped')
            if info_table:
                rows = info_table.find_all('tr')
                for row in rows:
                    header = row.find('th').get_text(strip=True) if row.find('th') else ""
                    value = row.find('td').get_text(strip=True) if row.find('td') else ""
                    product_info[header] = value
            
            return {
                'title': title,
                'price': price,
                'description': description,
                **product_info,
                'url': book_url,
                'scraped_at': time.strftime('%Y-%m-%d %H:%M:%S')
            }
            
        except requests.RequestException as e:
            logger.error(f"Ошибка при получении детальной информации о книге: {e}")
            return {}
    
    def save_to_json(self, data: List[Dict], filename: str = "books_data.json"):
        """Сохранение данных в JSON файл"""
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            logger.info(f"Данные сохранены в JSON файл: {filename}")
        except Exception as e:
            logger.error(f"Ошибка при сохранении в JSON: {e}")
    
    def save_to_csv(self, data: List[Dict], filename: str = "books_data.csv"):
        """Сохранение данных в CSV файл"""
        try:
            if not data:
                logger.warning("Нет данных для сохранения")
                return
            
            with open(filename, 'w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=data[0].keys())
                writer.writeheader()
                writer.writerows(data)
            logger.info(f"Данные сохранены в CSV файл: {filename}")
        except Exception as e:
            logger.error(f"Ошибка при сохранении в CSV: {e}")
    
    def analyze_books_data(self, books: List[Dict]) -> Dict:
        """
        Анализ собранных данных о книгах
        
        Args:
            books: Список книг для анализа
        
        Returns:
            Словарь с аналитикой
        """
        if not books:
            return {}
        
        total_books = len(books)
        price_sum = 0
        price_count = 0
        rating_distribution = {}
        
        for book in books:
            # Анализ цен
            price_str = book.get('price', '')
            if price_str and price_str != 'N/A':
                try:
                    price = float(price_str.replace('£', ''))
                    price_sum += price
                    price_count += 1
                except ValueError:
                    pass
            
            # Распределение рейтингов
            rating = book.get('rating', 'N/A')
            rating_distribution[rating] = rating_distribution.get(rating, 0) + 1
        
        avg_price = price_sum / price_count if price_count > 0 else 0
        
        return {
            'total_books': total_books,
            'average_price': round(avg_price, 2),
            'rating_distribution': rating_distribution,
            'books_with_price': price_count
        }


def main():
    """Пример использования парсера книг"""
    parser = BookParser()
    
    logger.info("Запуск парсера книг...")
    
    # Получение всех категорий
    categories = parser.get_all_categories()
    print("Доступные категории:")
    for i, category in enumerate(categories[:5], 1):  # Показываем первые 5
        print(f"{i}. {category['name']}")
    
    # Сбор книг из категории Travel
    travel_category = next((cat for cat in categories if 'travel' in cat['name'].lower()), None)
    
    if travel_category:
        logger.info(f"Сбор книг из категории: {travel_category['name']}")
        travel_books = parser.get_books_from_category(travel_category['url'], max_books=20)
        
        print(f"\nСобрано книг в категории '{travel_category['name']}': {len(travel_books)}")
        
        # Вывод первых 3 книг
        for i, book in enumerate(travel_books[:3], 1):
            print(f"\n{i}. {book['title']}")
            print(f"   Цена: {book['price']}")
            print(f"   Рейтинг: {book['rating']}")
            print(f"   Наличие: {book['availability']}")
        
        # Анализ данных
        analytics = parser.analyze_books_data(travel_books)
        print(f"\nАналитика:")
        print(f"Всего книг: {analytics.get('total_books', 0)}")
        print(f"Средняя цена: £{analytics.get('average_price', 0)}")
        print(f"Распределение рейтингов: {analytics.get('rating_distribution', {})}")
        
        # Сохранение результатов
        parser.save_to_json(travel_books, "travel_books.json")
        parser.save_to_csv(travel_books, "travel_books.csv")
        
        # Получение детальной информации о первой книге
        if travel_books:
            first_book_url = travel_books[0]['url']
            detailed_info = parser.get_detailed_book_info(first_book_url)
            print(f"\nДетальная информация о книге '{detailed_info.get('title')}':")
            for key, value in list(detailed_info.items())[:5]:  # Показываем первые 5 полей
                print(f"   {key}: {value}")
    
    else:
        logger.warning("Категория Travel не найдена")


if __name__ == "__main__":
    main()