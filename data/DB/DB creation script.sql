CREATE DATABASE CompanyProductsDB;
GO

USE CompanyProductsDB;
GO

-- Типы партнёров
CREATE TABLE PartnerTypes (
    Id INT PRIMARY KEY IDENTITY(1,1),
    Name NVARCHAR(100) NOT NULL UNIQUE
);

-- Партнёры
CREATE TABLE Partners (
    Id INT PRIMARY KEY IDENTITY(1,1),
    PartnerTypeId INT NOT NULL FOREIGN KEY REFERENCES PartnerTypes(Id),
    Name NVARCHAR(200) NOT NULL,
    DirectorFullName NVARCHAR(200),
    LegalAddress NVARCHAR(300),
    INN NVARCHAR(20),
    Phone NVARCHAR(50),
    Email NVARCHAR(100),
    Rating INT NOT NULL CHECK (Rating >= 0)
);

-- Типы продукции
CREATE TABLE ProductTypes (
    Id INT PRIMARY KEY IDENTITY(1,1),
    Name NVARCHAR(100) NOT NULL,
    Coefficient DECIMAL(10,4) NOT NULL
);

-- Продукция
CREATE TABLE Products (
    Id INT PRIMARY KEY IDENTITY(1,1),
    ProductTypeId INT NOT NULL FOREIGN KEY REFERENCES ProductTypes(Id),
    Article NVARCHAR(50) UNIQUE,
    Name NVARCHAR(200) NOT NULL,
    MinPartnerCost DECIMAL(18,2) NOT NULL CHECK (MinPartnerCost >= 0),
    Param1 DECIMAL(18,4) NOT NULL DEFAULT 1.0,
    Param2 DECIMAL(18,4) NOT NULL DEFAULT 1.0,
    StockQuantity INT NOT NULL DEFAULT 0 CHECK (StockQuantity >= 0)
);

-- Типы материалов
CREATE TABLE MaterialTypes (
    Id INT PRIMARY KEY IDENTITY(1,1),
    Name NVARCHAR(100) NOT NULL,
    DefectPercent DECIMAL(5,2) NOT NULL DEFAULT 0
);

-- Материалы (сырьё)
CREATE TABLE Materials (
    Id INT PRIMARY KEY IDENTITY(1,1),
    MaterialTypeId INT NOT NULL FOREIGN KEY REFERENCES MaterialTypes(Id),
    Name NVARCHAR(200) NOT NULL,
    StockQuantity DECIMAL(18,2) NOT NULL CHECK (StockQuantity >= 0)
);

-- Связь продукции с материалами
CREATE TABLE ProductMaterials (
    Id INT PRIMARY KEY IDENTITY(1,1),
    ProductId INT NOT NULL FOREIGN KEY REFERENCES Products(Id),
    MaterialId INT NOT NULL FOREIGN KEY REFERENCES Materials(Id),
    QuantityPerUnit DECIMAL(18,4) NOT NULL CHECK (QuantityPerUnit > 0)
);

-- Заявки
CREATE TABLE Orders (
    Id INT PRIMARY KEY IDENTITY(1,1),
    PartnerId INT NOT NULL FOREIGN KEY REFERENCES Partners(Id),
    OrderDate DATETIME NOT NULL DEFAULT GETDATE(),
    Status NVARCHAR(50) NOT NULL DEFAULT 'Не выполнен',
    TotalCost DECIMAL(18,2) NULL
);

-- Состав заявки
CREATE TABLE OrderProducts (
    Id INT PRIMARY KEY IDENTITY(1,1),
    OrderId INT NOT NULL FOREIGN KEY REFERENCES Orders(Id) ON DELETE CASCADE,
    ProductId INT NOT NULL FOREIGN KEY REFERENCES Products(Id),
    Quantity INT NOT NULL CHECK (Quantity > 0),
    UnitPrice DECIMAL(18,2) NOT NULL
);

-- Индексы
CREATE INDEX IX_Orders_PartnerId ON Orders(PartnerId);
CREATE INDEX IX_OrderProducts_OrderId ON OrderProducts(OrderId);