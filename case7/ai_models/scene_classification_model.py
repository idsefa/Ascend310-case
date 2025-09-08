#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
场景分类模型模块
基于深度学习的场景识别和分类功能
"""

import cv2
import numpy as np
import torch
import torch.nn as nn
import torchvision.transforms as transforms
import torchvision.models as models
from typing import List, Dict, Tuple, Optional
from pathlib import Path
from loguru import logger
import json
from PIL import Image

class SceneClassificationModel:
    """
    场景分类模型类
    基于预训练的深度学习模型进行场景分类
    """
    
    def __init__(self, config: Dict):
        """
        初始化场景分类模型
        
        Args:
            config: 配置字典
        """
        self.config = config
        self.scene_config = config.get('ai_models', {}).get('scene_classification', {})
        self.model_name = self.scene_config.get('model_name', 'resnet50')
        self.model_path = self.scene_config.get('model_path', './ai_models/scene_classification/')
        self.top_k = self.scene_config.get('top_k', 5)
        
        # 设备配置
        self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        
        # 初始化模型
        self.model = None
        self.transform = None
        self.class_names = []
        
        # 加载模型和预处理
        self._load_model()
        self._setup_transform()
        self._load_class_names()
        
        logger.info(f"场景分类模型初始化完成，使用设备: {self.device}")
    
    def _load_model(self):
        """
        加载场景分类模型
        """
        try:
            if self.model_name.lower() == 'resnet50':
                # 使用预训练的ResNet50
                self.model = models.resnet50(pretrained=True)
                # 替换最后一层以适应场景分类
                num_features = self.model.fc.in_features
                self.model.fc = nn.Linear(num_features, 365)  # Places365数据集有365个场景类别
                
                # 尝试加载预训练的Places365权重
                places365_path = Path(self.model_path) / 'resnet50_places365.pth'
                if places365_path.exists():
                    checkpoint = torch.load(places365_path, map_location=self.device)
                    self.model.load_state_dict(checkpoint)
                    logger.info("加载Places365预训练权重")
                else:
                    logger.info("使用ImageNet预训练权重")
                    
            elif self.model_name.lower() == 'resnet18':
                self.model = models.resnet18(pretrained=True)
                num_features = self.model.fc.in_features
                self.model.fc = nn.Linear(num_features, 365)
                
            elif self.model_name.lower() == 'densenet161':
                self.model = models.densenet161(pretrained=True)
                num_features = self.model.classifier.in_features
                self.model.classifier = nn.Linear(num_features, 365)
                
            else:
                # 默认使用ResNet50
                self.model = models.resnet50(pretrained=True)
                num_features = self.model.fc.in_features
                self.model.fc = nn.Linear(num_features, 365)
            
            # 设置为评估模式
            self.model.eval()
            self.model.to(self.device)
            
            logger.info(f"场景分类模型 {self.model_name} 加载成功")
            
        except Exception as e:
            logger.error(f"模型加载失败: {e}")
            raise
    
    def _setup_transform(self):
        """
        设置图像预处理变换
        """
        self.transform = transforms.Compose([
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize(
                mean=[0.485, 0.456, 0.406],
                std=[0.229, 0.224, 0.225]
            )
        ])
    
    def _load_class_names(self):
        """
        加载场景类别名称
        """
        try:
            # Places365场景类别
            places365_classes = [
                'abbey', 'airplane_cabin', 'airport_terminal', 'alley', 'amphitheater',
                'amusement_arcade', 'amusement_park', 'anechoic_chamber', 'apartment_building/outdoor',
                'apse/indoor', 'aquarium', 'aqueduct', 'arcade', 'arch', 'archive',
                'arrival_gate/outdoor', 'art_gallery', 'art_school', 'art_studio', 'assembly_line',
                'athletic_field/outdoor', 'atrium/public', 'attic', 'auditorium', 'auto_factory',
                'badlands', 'badminton_court/indoor', 'baggage_claim', 'bakery/shop', 'ball_pit',
                'ballroom', 'bamboo_forest', 'banquet_hall', 'bar', 'barn',
                'barndoor', 'baseball_field', 'basement', 'basilica/outdoor', 'basketball_court/outdoor',
                'bathroom', 'batters_box', 'bayou', 'bazaar/indoor', 'bazaar/outdoor',
                'beach', 'beauty_salon', 'bedroom', 'beer_garden', 'beer_hall',
                'berth', 'biology_laboratory', 'bistro/indoor', 'boardwalk', 'boat_deck',
                'boathouse', 'bookstore', 'booth/indoor', 'botanical_garden', 'bow_window/indoor',
                'bowling_alley', 'boxing_ring', 'bridge', 'building_facade', 'bullring',
                'burial_chamber', 'bus_interior', 'bus_station/indoor', 'butchers_shop', 'butte',
                'cabin/outdoor', 'cafeteria', 'campsite', 'campus', 'canal/natural',
                'canal/urban', 'candy_store', 'canyon', 'car_interior/backseat', 'car_interior/frontseat',
                'carrousel', 'casino/indoor', 'castle', 'catacomb', 'cathedral/indoor',
                'cathedral/outdoor', 'cavern/indoor', 'cemetery', 'chalet', 'cheese_factory',
                'chemistry_lab', 'chicken_coop/outdoor', 'childs_room', 'chinatown', 'church/indoor',
                'church/outdoor', 'classroom', 'clean_room', 'cliff', 'cloister/indoor',
                'closet', 'clothing_store', 'coast', 'cockpit', 'coffee_shop',
                'computer_room', 'conference_center', 'conference_room', 'construction_site', 'control_room',
                'control_tower/outdoor', 'corn_field', 'corral', 'corridor', 'cottage_garden',
                'courthouse', 'courtroom', 'courtyard', 'creek', 'crevasse',
                'crosswalk', 'cubicle/office', 'dam', 'delicatessen', 'dentists_office',
                'desert/sand', 'desert/vegetation', 'diner/indoor', 'diner/outdoor', 'dinette/home',
                'dinette/vehicle', 'dining_car', 'dining_room', 'discotheque', 'dock',
                'doorway/outdoor', 'dorm_room', 'driveway', 'driving_range/outdoor', 'drugstore',
                'electrical_substation', 'elevator/door', 'elevator_shaft', 'embassy', 'engine_room',
                'escalator/indoor', 'excavation', 'factory/indoor', 'fairway', 'fastfood_restaurant',
                'field/cultivated', 'field/wild', 'fire_escape', 'fire_station', 'fishpond',
                'florist_shop/indoor', 'food_court', 'forest/broadleaf', 'forest/needleleaf', 'forest_path',
                'forest_road', 'formal_garden', 'fountain', 'galley', 'game_room',
                'garage/indoor', 'garage/outdoor', 'gas_station', 'gazebo/exterior', 'general_store/indoor',
                'general_store/outdoor', 'gift_shop', 'golf_course', 'greenhouse/indoor', 'greenhouse/outdoor',
                'grotto', 'gymnasium/indoor', 'hangar/indoor', 'hangar/outdoor', 'harbor',
                'hayfield', 'heliport', 'herb_garden', 'highway', 'hill',
                'home_office', 'hospital', 'hospital_room', 'hot_spring', 'hotel/outdoor',
                'hotel_room', 'house', 'hunting_lodge/outdoor', 'ice_cream_parlor', 'ice_floe',
                'ice_shelf', 'ice_skating_rink/indoor', 'ice_skating_rink/outdoor', 'iceberg', 'igloo',
                'industrial_area', 'inn/outdoor', 'islet', 'jacuzzi/indoor', 'jail/indoor',
                'jail_cell', 'jewelry_shop', 'kasbah', 'kennel/outdoor', 'kindergarten_classroom',
                'kitchen', 'kitchenette', 'labyrinth/outdoor', 'lake/natural', 'landfill',
                'landing_deck', 'laundromat', 'lecture_room', 'library/indoor', 'library/outdoor',
                'lido_deck/outdoor', 'lift_bridge', 'lighthouse', 'limousine_interior', 'living_room',
                'lobby', 'lock_chamber', 'locker_room', 'mansion', 'manufactured_home',
                'market/indoor', 'market/outdoor', 'marsh', 'martial_arts_gym', 'mausoleum',
                'medina', 'moat/water', 'monastery/outdoor', 'mosque/indoor', 'mosque/outdoor',
                'motel', 'mountain', 'mountain_path', 'mountain_snowy', 'movie_theater/indoor',
                'museum/indoor', 'music_store', 'music_studio', 'nuclear_power_plant/outdoor', 'nursery',
                'nursing_home', 'oast_house', 'ocean', 'office', 'office_building',
                'oil_refinery/outdoor', 'oilrig', 'operating_room', 'orchard', 'outhouse/outdoor',
                'pagoda', 'palace', 'pantry', 'park', 'parking_garage/indoor',
                'parking_garage/outdoor', 'parking_lot', 'parlor', 'pasture', 'patio',
                'pavilion', 'pharmacy', 'phone_booth', 'physics_laboratory', 'picnic_area',
                'pilothouse/indoor', 'planetarium/outdoor', 'playground', 'playroom', 'plaza',
                'podium/indoor', 'podium/outdoor', 'pond', 'poolroom/establishment', 'poolroom/home',
                'power_plant/outdoor', 'promenade_deck', 'pub/indoor', 'pulpit', 'putting_green',
                'racecourse', 'raceway', 'raft', 'railroad_track', 'rainforest',
                'reception', 'recreation_room', 'residential_neighborhood', 'restaurant', 'restaurant_kitchen',
                'restaurant_patio', 'rice_paddy', 'riding_arena', 'river', 'rock_arch',
                'rope_bridge', 'ruin', 'runway', 'sandbar', 'sandbox',
                'sauna', 'schoolhouse', 'sea_cliff', 'server_room', 'shed',
                'shoe_shop', 'shopfront', 'shopping_mall/indoor', 'shower', 'skatepark',
                'ski_lodge', 'ski_resort', 'ski_slope', 'sky', 'skyscraper',
                'slum', 'snowfield', 'soccer_field', 'stable', 'stadium/baseball',
                'stadium/football', 'stage/indoor', 'stage/outdoor', 'staircase', 'street',
                'subway_station/platform', 'supermarket', 'swamp', 'swimming_hole', 'swimming_pool/indoor',
                'swimming_pool/outdoor', 'synagogue/indoor', 'synagogue/outdoor', 'television_studio', 'temple/east_asia',
                'temple/south_asia', 'tennis_court/indoor', 'tennis_court/outdoor', 'tent/outdoor', 'theater/indoor_procenium',
                'theater/indoor_seats', 'thriftshop', 'throne_room', 'ticket_booth', 'toll_plaza',
                'topiary_garden', 'tower', 'toyshop', 'track/outdoor', 'train_railway',
                'train_station/platform', 'tree_farm', 'tree_house', 'trench', 'tundra',
                'underwater/coral_reef', 'utility_room', 'valley', 'van_interior', 'vegetable_garden',
                'veranda', 'veterinarians_office', 'viaduct', 'videostore', 'village',
                'vineyard', 'volcano', 'volleyball_court/indoor', 'volleyball_court/outdoor', 'waiting_room',
                'warehouse/indoor', 'water_park', 'water_tower', 'waterfall/block', 'waterfall/fan',
                'waterfall/plunge', 'watering_hole', 'wave', 'wet_bar', 'wheat_field',
                'wind_farm', 'windmill', 'wine_cellar/barrel_storage', 'wine_cellar/bottle_storage', 'workshop',
                'yard', 'youth_hostel'
            ]
            
            self.class_names = places365_classes
            
            # 尝试从文件加载自定义类别名称
            class_file = Path(self.model_path) / 'scene_classes.json'
            if class_file.exists():
                with open(class_file, 'r', encoding='utf-8') as f:
                    custom_classes = json.load(f)
                    if custom_classes:
                        self.class_names = custom_classes
                        logger.info(f"加载自定义场景类别: {len(self.class_names)} 个类别")
            else:
                logger.info(f"使用Places365场景类别: {len(self.class_names)} 个类别")
                
        except Exception as e:
            logger.error(f"加载场景类别失败: {e}")
            # 使用基本场景类别作为备用
            self.class_names = [
                'indoor', 'outdoor', 'natural', 'urban', 'residential',
                'commercial', 'industrial', 'recreational', 'transportation', 'other'
            ]
    
    def classify_scene(self, image: np.ndarray) -> List[Dict]:
        """
        对图像进行场景分类
        
        Args:
            image: 输入图像 (BGR格式)
        
        Returns:
            场景分类结果列表
        """
        try:
            # 转换为RGB格式
            rgb_image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            pil_image = Image.fromarray(rgb_image)
            
            # 预处理
            input_tensor = self.transform(pil_image).unsqueeze(0).to(self.device)
            
            # 推理
            with torch.no_grad():
                outputs = self.model(input_tensor)
                probabilities = torch.nn.functional.softmax(outputs[0], dim=0)
            
            # 获取top-k结果
            top_k_prob, top_k_indices = torch.topk(probabilities, self.top_k)
            
            results = []
            for i in range(self.top_k):
                class_idx = top_k_indices[i].item()
                probability = top_k_prob[i].item()
                class_name = self.class_names[class_idx] if class_idx < len(self.class_names) else f"scene_{class_idx}"
                
                results.append({
                    'class_id': class_idx,
                    'class_name': class_name,
                    'probability': probability,
                    'confidence': probability
                })
            
            logger.debug(f"场景分类完成，主要场景: {results[0]['class_name']} ({results[0]['probability']:.3f})")
            return results
            
        except Exception as e:
            logger.error(f"场景分类失败: {e}")
            return []
    
    def get_scene_category(self, scene_name: str) -> str:
        """
        获取场景的大类别
        
        Args:
            scene_name: 场景名称
        
        Returns:
            场景大类别
        """
        # 定义场景大类别映射
        category_mapping = {
            'indoor': ['bedroom', 'kitchen', 'living_room', 'bathroom', 'office', 'classroom', 'restaurant', 'shop', 'museum'],
            'outdoor': ['street', 'park', 'garden', 'beach', 'mountain', 'forest', 'field', 'sky'],
            'natural': ['forest', 'mountain', 'beach', 'lake', 'river', 'desert', 'ocean', 'waterfall'],
            'urban': ['street', 'building', 'city', 'highway', 'bridge', 'plaza', 'market'],
            'residential': ['house', 'apartment', 'bedroom', 'kitchen', 'living_room', 'yard'],
            'commercial': ['shop', 'restaurant', 'office', 'mall', 'hotel', 'bank'],
            'recreational': ['park', 'playground', 'stadium', 'theater', 'gym', 'pool'],
            'transportation': ['airport', 'train_station', 'highway', 'bridge', 'parking']
        }
        
        scene_lower = scene_name.lower()
        for category, keywords in category_mapping.items():
            for keyword in keywords:
                if keyword in scene_lower:
                    return category
        
        return 'other'
    
    def process_image(self, image: np.ndarray) -> Dict:
        """
        处理图像，进行场景分析
        
        Args:
            image: 输入图像
        
        Returns:
            处理结果字典
        """
        result = {
            'scenes': [],
            'primary_scene': None,
            'scene_category': None,
            'indoor_outdoor': None,
            'confidence': 0.0
        }
        
        try:
            # 场景分类
            scene_results = self.classify_scene(image)
            
            if scene_results:
                result['scenes'] = scene_results
                result['primary_scene'] = scene_results[0]['class_name']
                result['confidence'] = scene_results[0]['confidence']
                result['scene_category'] = self.get_scene_category(result['primary_scene'])
                
                # 判断室内外
                primary_scene = result['primary_scene'].lower()
                if any(keyword in primary_scene for keyword in ['indoor', 'room', 'office', 'kitchen', 'bedroom']):
                    result['indoor_outdoor'] = 'indoor'
                elif any(keyword in primary_scene for keyword in ['outdoor', 'street', 'park', 'beach', 'mountain']):
                    result['indoor_outdoor'] = 'outdoor'
                else:
                    # 基于概率判断
                    indoor_prob = sum([s['probability'] for s in scene_results if 'indoor' in s['class_name'].lower()])
                    outdoor_prob = sum([s['probability'] for s in scene_results if 'outdoor' in s['class_name'].lower()])
                    result['indoor_outdoor'] = 'indoor' if indoor_prob > outdoor_prob else 'outdoor'
            
            logger.info(f"场景分析完成: {result['primary_scene']} ({result['confidence']:.3f}), 类别: {result['scene_category']}")
            return result
            
        except Exception as e:
            logger.error(f"图像场景分析失败: {e}")
            return result
    
    def get_supported_scenes(self) -> List[str]:
        """
        获取支持的场景类别
        
        Returns:
            场景类别列表
        """
        return self.class_names.copy()
    
    def get_model_info(self) -> Dict:
        """
        获取模型信息
        
        Returns:
            模型信息字典
        """
        return {
            'model_name': self.model_name,
            'num_classes': len(self.class_names),
            'top_k': self.top_k,
            'device': str(self.device),
            'input_size': '224x224'
        }