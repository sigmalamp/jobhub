# JobHub

Агрегатор вакансий РФ: **hh.ru**, **Хабр Карьера**, **SuperJob**, **Работа России**, **GeekJob**, **Работа.ру**.

## Правила

**IT** (Junior/Middle): Java / Python / Go Developer, DevOps Engineer  
- СПб — офис и удалёнка  
- другие регионы — только удалёнка  

**Другие удалённые (только remote):** frontend, QA/тестировщик, аналитики, PM, сисадмин,
техподдержка/helpdesk, вёрстка, 1С, техписатель, асессор, разметка данных, IT-подработка/фриланс

Данные обновляются **раз в сутки** (при старте, если кэш пуст, и каждые 24 ч). При обновлении старый набор полностью заменяется.

## Стек

Python · UV · FastAPI · Redis · Svelte · Docker Compose

## Запуск

Только через Docker:

```bash
docker compose up --build
```

- UI + API: **http://127.0.0.1:5174**  
- Health: http://127.0.0.1:5174/api/health  

Фон: `docker compose up --build -d` · стоп: `docker compose down`

> Порт `5173` занят другим проектом — JobHub слушает **5174**.

## API

- `GET /api/health`
- `GET /api/vacancies?category=all|it|other&source=…&q=&page=1`
- `GET /api/vacancies.csv?category=…&source=…&q=` — экспорт CSV (те же фильтры)
- `POST /api/refresh` — ручное обновление

В UI кнопка **CSV** скачивает текущую выборку (с учётом фильтров).
