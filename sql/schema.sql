-- ============================================================
-- 商品与库存管理系统 · 建表脚本
-- 数据库：SeekDB（MySQL 兼容）
-- 执行：python tools/远程SQL控制台.py -f sql/schema.sql
-- 说明：可重复执行，会先删除同名表
-- ============================================================

CREATE DATABASE IF NOT EXISTS shopdb DEFAULT CHARSET utf8mb4;
USE shopdb;

DROP TABLE IF EXISTS stock_order_item;
DROP TABLE IF EXISTS stock_order;
DROP TABLE IF EXISTS stock;
DROP TABLE IF EXISTS product_supplier;
DROP TABLE IF EXISTS product;
DROP TABLE IF EXISTS supplier;
DROP TABLE IF EXISTS category;
DROP TABLE IF EXISTS users;

-- ------------------------------------------------------------
-- 用户：登录与角色
-- role: admin 管理员 / operator 仓库操作员 / viewer 查询用户
-- ------------------------------------------------------------
CREATE TABLE users (
    user_id       INT PRIMARY KEY AUTO_INCREMENT,
    username      VARCHAR(50)  NOT NULL,
    password_hash VARCHAR(200) NOT NULL,
    real_name     VARCHAR(50)  NOT NULL,
    role          VARCHAR(20)  NOT NULL DEFAULT 'viewer',
    status        VARCHAR(10)  NOT NULL DEFAULT 'active',
    created_at    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uk_users_username UNIQUE (username),
    CONSTRAINT ck_users_role CHECK (role IN ('admin', 'operator', 'viewer'))
);

-- ------------------------------------------------------------
-- 商品分类：支持一级/二级
-- ------------------------------------------------------------
CREATE TABLE category (
    cat_id    INT PRIMARY KEY AUTO_INCREMENT,
    name      VARCHAR(50) NOT NULL,
    parent_id INT NULL,
    sort_no   INT NOT NULL DEFAULT 0,
    CONSTRAINT uk_category_name UNIQUE (name),
    CONSTRAINT fk_category_parent FOREIGN KEY (parent_id) REFERENCES category(cat_id)
);

-- ------------------------------------------------------------
-- 供应商
-- ------------------------------------------------------------
CREATE TABLE supplier (
    supplier_id INT PRIMARY KEY AUTO_INCREMENT,
    name        VARCHAR(100) NOT NULL,
    contact     VARCHAR(50),
    phone       VARCHAR(30),
    address     VARCHAR(200),
    status      VARCHAR(10) NOT NULL DEFAULT 'active',
    CONSTRAINT uk_supplier_name UNIQUE (name)
);

-- ------------------------------------------------------------
-- 商品主表
-- status: on 在售 / off 下架
-- ------------------------------------------------------------
CREATE TABLE product (
    product_id INT PRIMARY KEY AUTO_INCREMENT,
    sku        VARCHAR(40)   NOT NULL,
    name       VARCHAR(120)  NOT NULL,
    cat_id     INT           NOT NULL,
    brand      VARCHAR(60),
    spec       VARCHAR(120),
    unit       VARCHAR(10)   NOT NULL DEFAULT '件',
    price      DECIMAL(10,2) NOT NULL DEFAULT 0,
    cost       DECIMAL(10,2) NOT NULL DEFAULT 0,
    status     VARCHAR(10)   NOT NULL DEFAULT 'on',
    intro      TEXT,
    embedding  VECTOR(1024)   NULL,
    embedding_status VARCHAR(20) NOT NULL DEFAULT 'pending',
    embedding_error  VARCHAR(500) NULL,
    embedding_updated_at DATETIME NULL,
    created_at DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uk_product_sku UNIQUE (sku),
    CONSTRAINT fk_product_cat FOREIGN KEY (cat_id) REFERENCES category(cat_id),
    CONSTRAINT ck_product_price CHECK (price > 0),
    CONSTRAINT ck_product_cost CHECK (cost >= 0),
    CONSTRAINT ck_product_status CHECK (status IN ('on', 'off')),
    CONSTRAINT ck_product_embedding_status
        CHECK (embedding_status IN ('pending', 'ready', 'failed'))
);

CREATE INDEX idx_product_cat_price ON product (cat_id, price);
CREATE INDEX idx_product_status ON product (status);
CREATE INDEX idx_product_name ON product (name);
-- 向量索引：余弦距离，HNSW 近似检索。维度必须与 EMBEDDING_DIM 一致。
CREATE VECTOR INDEX idx_product_embedding ON product (embedding)
    WITH (distance=cosine, type=hnsw, lib=vsag);

-- ------------------------------------------------------------
-- 供货关系（商品 × 供应商，多对多）
-- ------------------------------------------------------------
CREATE TABLE product_supplier (
    product_id   INT NOT NULL,
    supplier_id  INT NOT NULL,
    supply_price DECIMAL(10,2) NOT NULL,
    min_qty      INT NOT NULL DEFAULT 1,
    lead_days    INT NOT NULL DEFAULT 3,
    PRIMARY KEY (product_id, supplier_id),
    CONSTRAINT fk_ps_product FOREIGN KEY (product_id) REFERENCES product(product_id),
    CONSTRAINT fk_ps_supplier FOREIGN KEY (supplier_id) REFERENCES supplier(supplier_id),
    CONSTRAINT ck_ps_price CHECK (supply_price > 0),
    CONSTRAINT ck_ps_minqty CHECK (min_qty > 0)
);

-- ------------------------------------------------------------
-- 库存：一个商品一行
-- ------------------------------------------------------------
CREATE TABLE stock (
    product_id   INT PRIMARY KEY,
    qty          INT NOT NULL DEFAULT 0,
    safety_stock INT NOT NULL DEFAULT 5,
    updated_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_stock_product FOREIGN KEY (product_id) REFERENCES product(product_id),
    CONSTRAINT ck_stock_qty CHECK (qty >= 0),
    CONSTRAINT ck_stock_safety CHECK (safety_stock >= 0)
);

CREATE INDEX idx_stock_qty ON stock (qty);

-- ------------------------------------------------------------
-- 出入库单
-- type: in 入库 / out 出库 / return 退货入库
-- ------------------------------------------------------------
CREATE TABLE stock_order (
    order_id     INT PRIMARY KEY AUTO_INCREMENT,
    order_no     VARCHAR(40) NOT NULL,
    type         VARCHAR(10) NOT NULL,
    supplier_id  INT NULL,
    operator_id  INT NOT NULL,
    total_qty    INT NOT NULL DEFAULT 0,
    total_amount DECIMAL(12,2) NOT NULL DEFAULT 0,
    remark       VARCHAR(200),
    created_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uk_order_no UNIQUE (order_no),
    CONSTRAINT fk_order_supplier FOREIGN KEY (supplier_id) REFERENCES supplier(supplier_id),
    CONSTRAINT fk_order_operator FOREIGN KEY (operator_id) REFERENCES users(user_id),
    CONSTRAINT ck_order_type CHECK (type IN ('in', 'out', 'return')),
    CONSTRAINT ck_order_qty CHECK (total_qty > 0)
);

CREATE INDEX idx_order_created ON stock_order (created_at);
CREATE INDEX idx_order_type ON stock_order (type, created_at);

-- ------------------------------------------------------------
-- 出入库明细
-- ------------------------------------------------------------
CREATE TABLE stock_order_item (
    order_id   INT NOT NULL,
    product_id INT NOT NULL,
    qty        INT NOT NULL,
    price      DECIMAL(10,2) NOT NULL DEFAULT 0,
    PRIMARY KEY (order_id, product_id),
    CONSTRAINT fk_item_order FOREIGN KEY (order_id) REFERENCES stock_order(order_id),
    CONSTRAINT fk_item_product FOREIGN KEY (product_id) REFERENCES product(product_id),
    CONSTRAINT ck_item_qty CHECK (qty > 0)
);

CREATE INDEX idx_item_product ON stock_order_item (product_id);
