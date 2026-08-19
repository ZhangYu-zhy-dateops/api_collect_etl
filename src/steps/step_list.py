# src/steps/step_list.py

# 把steps文件夹下的文件名带扩展名加入到列表，首页main_app.py就会把它们加到分页
# step文件内要： TAB_TITLE = "第x步 xxx" 说明：分页标签名；class PageClass 说明：类名都是这个
step_list=['step1_ods_crawl.py',
           'step2_dwd_etl.py',
           'step3_ads_export.py'
           ]
