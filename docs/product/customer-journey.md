# Customer journey

| Этап | Цель / риск | Event | Metric / improvement hypothesis |
|---|---|---|---|
| Вход | Понять назначение | `session_started` | Time to first feed view |
| Лента | Найти релевантное | `news_feed_viewed`, `news_card_clicked` | Detail-view rate |
| Карточка | Понять факты | `news_detail_viewed`, `ai_analysis_viewed` | Meaningful scenario completion |
| Источник | Проверить вывод | `source_link_clicked` | Source verification rate |
| Чат | Уточнить вопрос | `chat_started`, `chat_message_sent` | Successful response rate |
| Возврат | Повторно использовать | future retention events | D1/D7 only after sufficient cohorts |

Событие просмотра AI считается после успешной загрузки карточки, а не при открытии маршрута.
