    location ~ ^/dashboard/laya/(health|v1/systemone)$ {
        auth_request /auth/verify;
        limit_except GET POST { deny all; }
        client_max_body_size 64k;
        rewrite ^/dashboard/laya/(.*)$ /$1 break;
        proxy_set_header Cookie "";
        proxy_set_header Authorization "";
        proxy_pass http://unix:/run/quantlab/studio.sock;
        add_header Cache-Control "no-store" always;
    }

