#pragma once
typedef void *orb_advert_t;
inline void mavlink_log_info(orb_advert_t *pub, const char *fmt, ...) { (void)pub; (void)fmt; }
inline void mavlink_log_critical(orb_advert_t *pub, const char *fmt, ...) { (void)pub; (void)fmt; }
