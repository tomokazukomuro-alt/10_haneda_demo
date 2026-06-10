FROM docker.io/library/nginx:alpine

# HTMLファイルを配信ディレクトリにコピー
COPY packing_3d_astar_offline_api.html /usr/share/nginx/html/
COPY packing_3d_astar_offline.html /usr/share/nginx/html/

# デフォルトページを API連携版に設定
RUN printf 'server {\n\
    listen 80;\n\
    root /usr/share/nginx/html;\n\
    index packing_3d_astar_offline_api.html;\n\
    location / {\n\
        try_files $uri $uri/ =404;\n\
    }\n\
}\n' > /etc/nginx/conf.d/default.conf

EXPOSE 80
