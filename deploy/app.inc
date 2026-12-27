root /usr/share/nginx/html;
client_max_body_size 42m;
proxy_read_timeout 300s;
gzip on;
gzip_types text/css application/javascript image/svg+xml application/json;
add_header X-Content-Type-Options nosniff always;
add_header Content-Security-Policy "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'; base-uri 'self'" always;
location ~ ^/api/(login|register|invitations/preview)/?$ {
  limit_req zone=login burst=6 nodelay;
  proxy_pass http://backend:8000;
}
location /api/ { proxy_pass http://backend:8000; }
location /assets/ { expires 30d; try_files $uri =404; }
location / { try_files $uri /index.html; }
